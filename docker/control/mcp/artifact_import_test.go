package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httptest"
	"net/netip"
	"os"
	osexec "os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

type attachmentFixtureTransport func(*http.Request) (*http.Response, error)

func (f attachmentFixtureTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	return f(req)
}

const fixtureAttachmentURL = "https://files.oaiusercontent.com/file?sig=fixture-secret"
const fixtureBlobHost = "oaisdmntprwestus3x01.blob.core.windows.net"
const fixtureBlobHostUnnumbered = "oaisdmntprwestus3.blob.core.windows.net"
const fixtureBlobURL = "https://" + fixtureBlobHost + "/file?sig=fixture-secret"

func fixtureDownload(ctx context.Context, transport http.RoundTripper, raw string) ([]byte, Out) {
	policy := defaultAttachmentPolicy()
	u, host, failure := policy.target(raw)
	if failure != nil {
		return nil, failure
	}
	var body bytes.Buffer
	if _, code := fetchAttachment(ctx, transport, u, &body, policy.fileLimit); code != "" {
		return nil, attachmentFailure(code, host)
	}
	return body.Bytes(), nil
}

func TestAttachmentDownload(t *testing.T) {
	for _, tc := range []struct {
		name, url, encoding, location, failure string
		status                                 int
		length                                 int64
		body                                   string
	}{
		{name: "valid", status: 200, length: 3, body: "a\x00b"},
		{name: "observed host", url: fixtureBlobURL, status: 200, length: 3, body: "a\x00b"},
		{name: "observed host explicit 443", url: "https://" + fixtureBlobHost + ":443/file", status: 200, length: 3, body: "a\x00b"},
		{name: "unnumbered blob host", url: "https://" + fixtureBlobHostUnnumbered + "/file", status: 200, length: 3, body: "a\x00b"},
		{name: "unnumbered blob host explicit 443", url: "https://" + fixtureBlobHostUnnumbered + ":443/file", status: 200, length: 3, body: "a\x00b"},
		{name: "unrelated blob account", url: "https://unrelated.blob.core.windows.net/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "unnumbered blob lookalike", url: "https://" + fixtureBlobHostUnnumbered + ".example.org/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "neighboring blob host", url: "https://oaisdmntprwestus3x02.blob.core.windows.net/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "blob lookalike", url: "https://" + fixtureBlobHost + ".example.org/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "blob non-443", url: "https://" + fixtureBlobHost + ":444/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "blob redirect", url: fixtureBlobURL, status: 302, location: fixtureAttachmentURL, failure: "ATTACHMENT_DOWNLOAD_REJECTED"},
		{name: "plain HTTP", url: "http://files.oaiusercontent.com/file", failure: "INVALID_ATTACHMENT_URL"},
		{name: "userinfo", url: "https://secret@files.oaiusercontent.com/file", failure: "INVALID_ATTACHMENT_URL"},
		{name: "fragment", url: fixtureAttachmentURL + "#secret", failure: "INVALID_ATTACHMENT_URL"},
		{name: "lookalike", url: "https://files.oaiusercontent.com.example.org/path?sig=fixture-secret", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "port", url: "https://files.oaiusercontent.com:444/file", failure: "ATTACHMENT_HOST_REJECTED"},
		{name: "redirect", status: 302, location: fixtureAttachmentURL, failure: "ATTACHMENT_DOWNLOAD_REJECTED"},
		{name: "expired", status: 403, failure: "ATTACHMENT_DOWNLOAD_REJECTED"},
		{name: "partial", status: 206, failure: "ATTACHMENT_DOWNLOAD_REJECTED"},
		{name: "encoding", status: 200, encoding: "gzip", failure: "ATTACHMENT_DOWNLOAD_REJECTED"},
		{name: "oversized header", status: 200, length: (16 << 20) + 1, failure: "ATTACHMENT_TOO_LARGE"},
		{name: "oversized stream", status: 200, length: -1, body: strings.Repeat("x", (16<<20)+1), failure: "ATTACHMENT_TOO_LARGE"},
		{name: "short", status: 200, length: 3, body: "a", failure: "ATTACHMENT_DOWNLOAD_FAILED"},
		{name: "transport error", status: -1, failure: "ATTACHMENT_DOWNLOAD_FAILED"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			target := tc.url
			if target == "" {
				target = fixtureAttachmentURL
			}
			hits := 0
			transport := attachmentFixtureTransport(func(req *http.Request) (*http.Response, error) {
				hits++
				if req.Method != "GET" || req.URL.String() != target ||
					!reflect.DeepEqual(req.Header, http.Header{"Accept-Encoding": {"identity"}}) {
					t.Error("unexpected outbound request")
				}
				if tc.status == -1 {
					return nil, errors.New("fixture-secret")
				}
				header := make(http.Header)
				if tc.encoding != "" {
					header.Set("Content-Encoding", tc.encoding)
				}
				if tc.location != "" {
					header.Set("Location", tc.location)
				}
				return &http.Response{StatusCode: tc.status, Header: header,
					ContentLength: tc.length, Body: io.NopCloser(strings.NewReader(tc.body))}, nil
			})
			data, failure := fixtureDownload(context.Background(), transport, target)
			wantHits := 1
			if tc.status == 0 {
				wantHits = 0
			}
			if hits != wantHits {
				t.Fatalf("outbound requests = %d, want %d", hits, wantHits)
			}
			if tc.failure == "" {
				if failure != nil || string(data) != tc.body {
					t.Fatal("fixture bytes were not returned")
				}
			} else if data != nil || failure["error"] != tc.failure ||
				strings.Contains(fmt.Sprint(failure), "fixture-secret") {
				t.Fatalf("unexpected failure: %v", failure)
			}
			if tc.name == "lookalike" && failure["host"] != "files.oaiusercontent.com.example.org" {
				t.Fatal("expected sanitized hostname")
			}
		})
	}
}

func TestAttachmentDNSPinning(t *testing.T) {
	ctx := context.Background()
	public := netip.MustParseAddr("8.8.8.8")
	for _, address := range []string{"0.1.2.3", "10.0.0.1", "100.64.0.1", "127.0.0.1", "169.254.169.254",
		"168.63.129.16", "172.16.0.1", "192.0.0.1", "192.0.2.1", "192.88.99.1", "192.168.0.1", "198.18.0.1",
		"198.51.100.1", "203.0.113.1", "224.0.0.1", "240.0.0.1", "255.255.255.255", "::", "::1",
		"::ffff:127.0.0.1", "::ffff:8.8.8.8", "64:ff9b::a00:1", "2001::1", "2001:db8::1",
		"2002:7f00:1::1", "3fff::1", "fd00::1", "fe80::1%eth0", "ff02::1"} {
		t.Run(address, func(t *testing.T) {
			transport := defaultAttachmentPolicy().transport(func(context.Context, string, string) ([]netip.Addr, error) {
				return []netip.Addr{public, netip.MustParseAddr(address)}, nil
			}, func(context.Context, string, string) (net.Conn, error) {
				t.Fatal("dialed with a nonpublic DNS result")
				return nil, nil
			})
			if _, err := transport.DialContext(ctx, "tcp", attachmentHost+":443"); err == nil {
				t.Fatal("unsafe DNS result accepted")
			}
		})
	}
	for _, ip := range []netip.Addr{public, netip.MustParseAddr("2606:4700::1111")} {
		hits := 0
		transport := defaultAttachmentPolicy().transport(func(_ context.Context, network, host string) ([]netip.Addr, error) {
			if network != "ip" || host != attachmentHost+"." {
				t.Fatal("unexpected DNS query")
			}
			return []netip.Addr{ip}, nil
		}, func(_ context.Context, network, address string) (net.Conn, error) {
			hits++
			if network != "tcp" || address != net.JoinHostPort(ip.String(), "443") {
				t.Fatal("connection was not pinned to validated address")
			}
			return nil, errors.New("offline fixture")
		})
		if transport.Proxy != nil || transport.TLSClientConfig != nil {
			t.Fatal("expected direct transport and default TLS certificate validation")
		}
		_, _ = transport.DialContext(ctx, "tcp", attachmentHost+":443")
		if hits != 1 {
			t.Fatal("expected one pinned connection attempt")
		}
	}
}

func TestAttachmentAzurePlatformAddress(t *testing.T) {
	for _, public := range []bool{false, true} {
		for _, mixed := range []bool{false, true} {
			policy := defaultAttachmentPolicy()
			policy.public = public
			addresses := []netip.Addr{netip.MustParseAddr("168.63.129.16")}
			if mixed {
				addresses = append([]netip.Addr{netip.MustParseAddr("8.8.8.8")}, addresses...)
			}
			transport := policy.transport(func(context.Context, string, string) ([]netip.Addr, error) {
				return addresses, nil
			}, func(context.Context, string, string) (net.Conn, error) {
				t.Fatal("dialed despite Azure platform address in DNS answer")
				return nil, nil
			})
			if _, err := transport.DialContext(t.Context(), "tcp", attachmentHost+":443"); !errors.Is(err, attachmentAddressRejected) {
				t.Fatalf("unexpected result in public=%v mixed=%v: %v", public, mixed, err)
			}
		}
	}
}

func TestAttachmentTLSHostname(t *testing.T) {
	for _, host := range []string{fixtureBlobHost, fixtureBlobHostUnnumbered} {
		t.Run(host, func(t *testing.T) {
			server := httptest.NewUnstartedServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
				t.Error("request reached a server with the wrong certificate hostname")
			}))
			sni := make(chan string, 1)
			server.TLS = &tls.Config{GetConfigForClient: func(hello *tls.ClientHelloInfo) (*tls.Config, error) {
				sni <- hello.ServerName
				return nil, nil
			}}
			server.StartTLS()
			defer server.Close()

			transport := defaultAttachmentPolicy().transport(func(_ context.Context, network, query string) ([]netip.Addr, error) {
				if network != "ip" || query != host+"." {
					t.Errorf("unexpected DNS query: %s %s", network, query)
				}
				return []netip.Addr{netip.MustParseAddr("8.8.8.8")}, nil
			}, func(ctx context.Context, network, address string) (net.Conn, error) {
				if address != "8.8.8.8:443" {
					t.Error("unexpected pinned address")
				}
				return (&net.Dialer{}).DialContext(ctx, network, server.Listener.Addr().String())
			})
			roots := x509.NewCertPool()
			roots.AddCert(server.Certificate())
			transport.TLSClientConfig = &tls.Config{RootCAs: roots}
			data, failure := fixtureDownload(context.Background(), transport, "https://"+host+"/file")
			if data != nil || failure["error"] != "ATTACHMENT_DOWNLOAD_FAILED" {
				t.Fatal("wrong TLS certificate hostname was accepted")
			}
			select {
			case got := <-sni:
				if got != host {
					t.Fatalf("unexpected TLS hostname: %q", got)
				}
			default:
				t.Fatal("TLS handshake did not reach the fixture server")
			}
		})
	}
}

func TestAttachmentBlobDialRejections(t *testing.T) {
	queries := 0
	transport := defaultAttachmentPolicy().transport(func(_ context.Context, network, host string) ([]netip.Addr, error) {
		queries++
		if network != "ip" || host != fixtureBlobHost+"." {
			t.Errorf("unexpected DNS query: %s %s", network, host)
		}
		return []netip.Addr{netip.MustParseAddr("10.0.0.1")}, nil
	}, func(context.Context, string, string) (net.Conn, error) {
		t.Error("dialed a rejected attachment destination")
		return nil, errors.New("offline fixture")
	})
	for _, address := range []string{
		"oaisdmntprwestus3x02.blob.core.windows.net:443",
		"unrelated.blob.core.windows.net:443",
		fixtureBlobHostUnnumbered + ".example.org:443",
		fixtureBlobHostUnnumbered + ":444",
		fixtureBlobHost + ".example.org:443",
		fixtureBlobHost + ":444",
		fixtureBlobHost + ":443",
	} {
		if _, err := transport.DialContext(context.Background(), "tcp", address); err == nil {
			t.Errorf("accepted rejected destination %s", address)
		}
	}
	if queries != 1 {
		t.Errorf("DNS queries = %d, want 1", queries)
	}
}

func TestAttachmentName(t *testing.T) {
	webp := []byte("RIFF\x12\x00\x00\x00WEBPVP8 ")
	for _, tc := range []struct {
		name string
		data []byte
		want string
	}{
		{"Screenshot from 2026-12-12 18-06-46.webp", webp, "Screenshot_from_2026-12-12_18-06-46.webp"},
		{"Already-safe_01.JPG", webp, "Already-safe_01.JPG"},
		{"", webp, "attachment.webp"},
		{"../folder/photo.png", webp, "attachment.webp"},
		{`folder\photo.png`, []byte{0, 1, 0xff}, "attachment.bin"},
		{"", []byte("\x89PNG\r\n\x1a\n"), "attachment.png"},
		{"", []byte("\xff\xd8\xff"), "attachment.jpg"},
		{"", []byte("GIF89a"), "attachment.gif"},
	} {
		if got := attachmentName(tc.name, tc.data); got != tc.want {
			t.Errorf("attachmentName(%q) = %q, want %q", tc.name, got, tc.want)
		}
	}
}

func TestAttachmentPolicyConfiguration(t *testing.T) {
	for _, tc := range []struct {
		name                            string
		env                             map[string]string
		allowNew, allowDefault, invalid bool
	}{
		{"defaults", nil, false, true, false},
		{"custom exact", map[string]string{"PANOLAB_ATTACHMENT_HOSTS": "new.example.org"}, true, false, false},
		{"public opt-in", map[string]string{"PANOLAB_ATTACHMENT_FETCH_POLICY": "public-https"}, true, true, false},
		{"wildcard", map[string]string{"PANOLAB_ATTACHMENT_HOSTS": "*.blob.core.windows.net"}, false, false, true},
		{"empty", map[string]string{"PANOLAB_ATTACHMENT_HOSTS": ""}, false, false, true},
		{"port", map[string]string{"PANOLAB_ATTACHMENT_HOSTS": "new.example.org:443"}, false, false, true},
		{"IP", map[string]string{"PANOLAB_ATTACHMENT_HOSTS": "8.8.8.8"}, false, false, true},
		{"bad mode", map[string]string{"PANOLAB_ATTACHMENT_FETCH_POLICY": "public"}, false, false, true},
		{"conflicting modes", map[string]string{"PANOLAB_ATTACHMENT_FETCH_POLICY": "public-https", "PANOLAB_ATTACHMENT_HOSTS": "new.example.org"}, false, false, true},
		{"batch smaller than file", map[string]string{"PANOLAB_ATTACHMENT_BATCH_BYTES": "32"}, false, false, true},
		{"unsustainable spool", map[string]string{"PANOLAB_ARTIFACT_FILE_BYTES": "25165825"}, false, false, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			policy, err := loadAttachmentPolicy(func(key string) (string, bool) { value, ok := tc.env[key]; return value, ok })
			if (err != nil) != tc.invalid {
				t.Fatalf("configuration error: %v", err)
			}
			if err == nil && (policy.allows("new.example.org") != tc.allowNew || policy.allows(attachmentHost) != tc.allowDefault) {
				t.Fatal("unexpected exact or public host authority")
			}
		})
	}
	policy := defaultAttachmentPolicy()
	policy.public = true
	for _, raw := range []string{"https://127.0.0.1/", "https://[::1]/", "https://fake", "https://new.example.org./",
		"https://169.254.169.254/", "https://new.example.org:444/", "https://creds@new.example.org/"} {
		if _, _, failure := policy.target(raw); failure == nil {
			t.Fatal("invalid public-policy target reached fetch")
		}
	}
	dials := 0
	transport := policy.transport(func(_ context.Context, _, hostname string) ([]netip.Addr, error) {
		if hostname != "new.example.org." {
			t.Fatal("expected absolute DNS query")
		}
		return []netip.Addr{netip.MustParseAddr("8.8.8.8"), netip.MustParseAddr("10.0.0.3")}, nil
	}, func(context.Context, string, string) (net.Conn, error) { dials++; return nil, errors.New("unexpected") })
	if _, err := transport.DialContext(t.Context(), "tcp", "new.example.org:443"); !errors.Is(err, attachmentAddressRejected) || dials != 0 {
		t.Fatal("mixed public and private DNS answers reached the dialer")
	}
}

func TestAttachmentImportNativeTransfer(t *testing.T) {
	ctx := t.Context()
	_, testSource, _, _ := runtime.Caller(0)
	testSource, err := filepath.EvalSymlinks(testSource)
	if err != nil {
		t.Fatal(err)
	}
	repo := filepath.Join(filepath.Dir(testSource), "../../..")
	root := t.TempDir()
	helper := filepath.Join(repo, "agent", "artifact.py")
	body := bytes.Repeat([]byte{0, 1, 0x80, 0xff, '\n', 'x', 0, 4}, (9<<20)/8)
	digest := fmt.Sprintf("%x", sha256.Sum256(body))
	t.Setenv("PANOLAB_ARTIFACT_FILE_BYTES", fmt.Sprint(len(body)))
	t.Setenv("PANOLAB_ATTACHMENT_FETCH_POLICY", "exact")
	t.Setenv("PANOLAB_ATTACHMENT_HOSTS", attachmentHost)
	t.Setenv("PANOLAB_ATTACHMENT_BATCH_BYTES", "16777216")
	t.Setenv("PANOLAB_ARTIFACT_STORE_BYTES", "17825792")
	policy, err := loadAttachmentPolicy(os.LookupEnv)
	if err != nil || policy.fileLimit != int64(len(body)) {
		t.Fatalf("configured file limit: %v", err)
	}
	var runCalls, downloadCalls atomic.Int32
	var devIdle, accessIdle atomic.Bool
	devIdle.Store(true)
	accessIdle.Store(true)
	dev, _ := nativeISEUnixFixture(t, developmentServer(func() (bool, error) { return devIdle.Load(), nil },
		func(ctx context.Context, argv []string, stdin io.Reader) Out {
			runCalls.Add(1)
			if !reflect.DeepEqual(argv, []string{"/usr/bin/python3", "-I", "-B", "/repo/agent/artifact.py", "receive-stream"}) {
				t.Error("unexpected receiver command")
				return nativeFailure("TEST_INVALID_COMMAND")
			}
			const program = `import runpy, sys
from pathlib import Path
source, build = sys.argv[1:]
helper = runpy.run_path(source)
helper["main"].__globals__["BUILD"] = Path(build)
sys.argv = [source, "receive-stream"]
sys.exit(helper["main"]())`
			cmd := osexec.CommandContext(ctx, argv[0], "-I", "-B", "-c", program, helper, root)
			cmd.Stdin = stdin
			stdout, err := cmd.Output()
			return Out{"ok": err == nil, "stdout": string(stdout)}
		}, policy.fileLimit))
	policy.hosts["new.example.org"] = true
	policy.batchLimit = 16 << 20
	transport := attachmentFixtureTransport(func(req *http.Request) (*http.Response, error) {
		downloadCalls.Add(1)
		if req.URL.Path == "/short" {
			return &http.Response{StatusCode: 200, ContentLength: int64(len(body)), Body: io.NopCloser(strings.NewReader("short"))}, nil
		}
		if req.URL.Path == "/empty" {
			return &http.Response{StatusCode: 200, ContentLength: 0, Body: http.NoBody}, nil
		}
		if strings.HasPrefix(req.URL.Path, "/small/") {
			data := strings.TrimPrefix(req.URL.Path, "/small/")
			return &http.Response{StatusCode: 200, ContentLength: int64(len(data)), Body: io.NopCloser(strings.NewReader(data))}, nil
		}
		if req.URL.Path == "/over" {
			return &http.Response{StatusCode: 200, ContentLength: -1, Body: io.NopCloser(io.MultiReader(bytes.NewReader(body), strings.NewReader("x")))}, nil
		}
		return &http.Response{StatusCode: 200, ContentLength: -1, Body: io.NopCloser(bytes.NewReader(body))}, nil
	})
	mgr := mcp.NewServer(&mcp.Implementation{Name: "test-access", Version: "1"}, nil)
	var dropped atomic.Bool
	devClient := *dev.client
	devClient.Transport = attachmentFixtureTransport(func(req *http.Request) (*http.Response, error) {
		response, err := dev.client.Transport.RoundTrip(req)
		if err == nil && req.Header.Get("X-Artifact-Name") == "lost.bin" && !dropped.Swap(true) {
			_, _ = io.Copy(io.Discard, response.Body)
			_ = response.Body.Close()
			return nil, io.ErrUnexpectedEOF
		}
		return response, err
	})
	importer := attachmentImporter{policy: policy, transport: transport, dev: &devClient, admit: func(context.Context) Out {
		if !accessIdle.Load() {
			return nativeFailure("ENGINEERING_BUSY")
		}
		return Out{"ok": true}
	}}
	importer.register(mgr)
	access := httptest.NewServer(mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return mgr },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true}))
	defer access.Close()
	client := mcp.NewClient(&mcp.Implementation{Name: "test-client", Version: "1"}, nil)
	session, err := client.Connect(ctx, &mcp.StreamableClientTransport{Endpoint: access.URL}, nil)
	if err != nil {
		t.Fatal(err)
	}
	defer session.Close()
	list, err := session.ListTools(ctx, nil)
	if err != nil || len(list.Tools) != 2 {
		t.Fatalf("list tools: %v", err)
	}
	for _, tool := range list.Tools {
		field, property := "file", attachmentFileSchema
		if tool.Name == "artifact_import_files" {
			field, property = "files", `{"type":"array","minItems":1,"maxItems":32,"items":`+property+`}`
		}
		got, _ := json.Marshal(Out{"schema": tool.InputSchema, "meta": tool.Meta})
		want := fmt.Sprintf(`{"schema":{"type":"object","properties":{%q:%s},"required":[%q],"additionalProperties":false},"meta":{"openai/fileParams":[%q]}}`, field, property, field, field)
		var actual, expected any
		if json.Unmarshal(got, &actual) != nil || json.Unmarshal([]byte(want), &expected) != nil || !reflect.DeepEqual(actual, expected) {
			t.Fatalf("unexpected tool descriptor: %s", got)
		}
	}
	var logs bytes.Buffer
	priorLog := log.Writer()
	log.SetOutput(&logs)
	defer log.SetOutput(priorLog)
	call := func(tool string, args Out, wantFailure string) Out {
		t.Helper()
		res, err := session.CallTool(ctx, &mcp.CallToolParams{Name: tool, Arguments: args})
		if err != nil || res == nil || res.IsError != (wantFailure != "") || len(res.Content) != 1 {
			t.Fatalf("unexpected call status: %v %v", res, err)
		}
		text := res.Content[0].(*mcp.TextContent).Text
		var result Out
		if json.Unmarshal([]byte(text), &result) != nil || !reflect.DeepEqual(map[string]any(result), res.StructuredContent) ||
			strings.Contains(text, "fixture-secret") || strings.Contains(text, "fixture-private-id") ||
			(wantFailure != "" && result["error"] != wantFailure) {
			t.Fatalf("unexpected result: %s", text)
		}
		return result
	}
	single := func(file any, failure string) Out { return call("artifact_import_file", Out{"file": file}, failure) }
	file := func(url, name string) Out {
		return Out{"download_url": url, "file_id": "fixture-private-id", "file_name": name}
	}
	first := file(fixtureAttachmentURL, "first.bin")
	second := file("https://new.example.org/second?sig=fixture-secret", "second.bin")
	rejected := file("https://unrelated.blob.core.windows.net/fixture-private-id?sig=fixture-secret", "denied.bin")
	deny := single(rejected, "ATTACHMENT_HOST_REJECTED")
	if deny["host"] != "unrelated.blob.core.windows.net" || deny["stage"] != "policy" ||
		deny["action"] == "" || !strings.Contains(logs.String(), fmt.Sprint(deny["correlation_id"])) ||
		strings.Contains(logs.String(), "fixture-secret") || strings.Contains(logs.String(), "fixture-private-id") {
		t.Fatal("unsafe or missing rejection diagnostics")
	}
	single(Out{"download_url": fixtureAttachmentURL}, "INVALID_ATTACHMENT")
	single(Out{"download_url": Out{"query": "fixture-secret"}, "file_id": "fixture-private-id"}, "INVALID_ATTACHMENT")
	call("artifact_import_files", Out{"files": make([]Out, 33)}, "INVALID_ATTACHMENT")
	beginEngineering()
	single(first, "ENGINEERING_BUSY")
	endEngineering()
	accessIdle.Store(false)
	single(first, "ENGINEERING_BUSY")
	accessIdle.Store(true)
	if downloadCalls.Load() != 0 || runCalls.Load() != 0 {
		t.Fatal("rejected request attempted transfer")
	}
	devIdle.Store(false)
	single(first, "ENGINEERING_BUSY")
	devIdle.Store(true)
	single(file("https://new.example.org/short?sig=fixture-secret", "short.bin"), "ATTACHMENT_DOWNLOAD_FAILED")
	single(file("https://new.example.org/over?sig=fixture-secret", "over.bin"), "ATTACHMENT_TOO_LARGE")
	if runCalls.Load() != 0 {
		t.Fatal("incomplete or over-limit upstream transfer reached Dev")
	}

	result := call("artifact_import_files", Out{"files": []Out{first, rejected, second}}, "")
	items := result["results"].([]any)
	if len(items) != 3 || result["all_imported"] != false {
		t.Fatalf("missing ordered results: %v", result)
	}
	for index, expected := range []string{"<success>", "ATTACHMENT_HOST_REJECTED", "ATTACHMENT_BATCH_LIMIT"} {
		item := items[index].(map[string]any)
		if (expected == "<success>" && item["ok"] != true) ||
			(expected != "<success>" && item["code"] != expected) || item["index"] != float64(index) {
			t.Fatalf("unexpected batch item %d: %v", index, item)
		}
	}
	firstResult := items[0].(map[string]any)
	id, _ := firstResult["id"].(string)
	const rangeProgram = `import base64, hashlib, runpy, sys
from pathlib import Path
from types import SimpleNamespace
source, build, artifact_id, size, digest = sys.argv[1:]
helper = runpy.run_path(source)
exchange = helper["exchange"]
exchange.__globals__["BUILD"] = Path(build)
offset = 0
received = hashlib.sha256()
while offset < int(size):
    part = exchange(SimpleNamespace(operation="get-range", id=artifact_id, offset=offset))
    assert part["id"] == artifact_id and part["sha256"] == digest
    assert part["size"] == int(size) and part["offset"] == offset
    data = base64.b64decode(part["data"], validate=True)
    assert part["next_offset"] == offset + len(data) and data
    received.update(data)
    offset = part["next_offset"]
assert offset == int(size) and received.hexdigest() == digest
print(received.hexdigest())`
	readback, err := osexec.CommandContext(ctx, "/usr/bin/python3", "-I", "-B", "-c",
		rangeProgram, helper, root, id, fmt.Sprint(len(body)), digest).CombinedOutput()
	if err != nil || strings.TrimSpace(string(readback)) != digest ||
		firstResult["sha256"] != digest || firstResult["size"] != float64(len(body)) {
		t.Fatalf("range readback identity mismatch: %v, %s", err, readback)
	}
	if retry := single(first, ""); retry["id"] != id {
		t.Fatal("retry changed artifact ID")
	}
	empty := file("https://new.example.org/empty", "empty.bin")
	batch := call("artifact_import_files", Out{"files": []Out{empty, empty}}, "")
	if batch["all_imported"] != true || len(batch["results"].([]any)) != 2 {
		t.Fatalf("valid multi-file or zero-byte import failed: %v", batch)
	}
	images := make([]Out, 19)
	for index := range images {
		images[index] = file(fmt.Sprintf("https://new.example.org/small/fixture-%02d?sig=fixture-secret", index), fmt.Sprintf("frame-%02d.webp", index))
	}
	batch = call("artifact_import_files", Out{"files": images}, "")
	batchItems := batch["results"].([]any)
	if batch["all_imported"] != true || len(batchItems) != len(images) {
		t.Fatal("19-file import did not complete")
	}
	for index, raw := range batchItems {
		item := raw.(map[string]any)
		name := fmt.Sprint(images[index]["file_name"])
		if item["index"] != float64(index) || item["name"] != name {
			t.Fatalf("19-file import changed selection order: %v", item)
		}
		path := filepath.Join(root, "artifacts", fmt.Sprint(item["id"]), "file-"+name)
		contents, err := os.ReadFile(path)
		expected := fmt.Sprintf("fixture-%02d", index)
		if err != nil || string(contents) != expected || item["sha256"] != fmt.Sprintf("%x", sha256.Sum256([]byte(expected))) {
			t.Fatalf("19-file import changed fixture identity at %d: %v", index, err)
		}
	}
	lost := file("https://new.example.org/empty", "lost.bin")
	single(lost, "ATTACHMENT_STORE_UNAVAILABLE")
	emptyDigest := fmt.Sprintf("%x", sha256.Sum256(nil))
	lostManifest, _ := json.Marshal(Out{"name": "lost.bin", "sha256": emptyDigest, "size": 0})
	lostID := fmt.Sprintf("%x", sha256.Sum256(lostManifest))
	published, err := os.Stat(filepath.Join(root, "artifacts", lostID, "file-lost.bin"))
	if err != nil || published.Size() != 0 || single(lost, "")["id"] != lostID {
		t.Fatalf("retry after lost response did not recover the published identity: %v", err)
	}
	if _, failure := sendAttachment(ctx, dev.client, io.MultiReader(bytes.NewReader(body), strings.NewReader("x")), "over.bin", int64(len(body))+1, digest); failure != "ATTACHMENT_STORE_FILE_LIMIT" {
		t.Fatalf("Dev configured max+1: %s", failure)
	}
	single(second, "ATTACHMENT_STORE_QUOTA")
	if _, failure := sendAttachment(ctx, dev.client, bytes.NewReader(body), "bad.bin", int64(len(body)), strings.Repeat("0", 64)); failure != "ATTACHMENT_STORE_QUOTA" {
		t.Fatalf("large stream quota diagnostic: %s", failure)
	}
	if _, failure := sendAttachment(ctx, dev.client, strings.NewReader("abcd"), "bad.bin", 4, strings.Repeat("0", 64)); failure != "ATTACHMENT_STORE_REJECTED" {
		t.Fatal("Dev accepted mismatched digest")
	}
	entries, err := os.ReadDir(filepath.Join(root, "artifacts"))
	if err != nil || len(entries) != 3+len(images) {
		t.Fatalf("failure left reservations behind: %v, %v", entries, err)
	}
	if strings.Contains(logs.String(), "fixture-secret") || strings.Contains(logs.String(), "fixture-private-id") {
		t.Fatal("attachment credentials reached owner-local diagnostics")
	}
}
