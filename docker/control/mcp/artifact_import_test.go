package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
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
		{name: "oversized header", status: 200, length: attachmentLimit + 1, failure: "ATTACHMENT_TOO_LARGE"},
		{name: "oversized stream", status: 200, length: -1, body: strings.Repeat("x", attachmentLimit+1), failure: "ATTACHMENT_TOO_LARGE"},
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
			data, failure := downloadAttachment(context.Background(), transport, target)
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
		"172.16.0.1", "192.0.0.1", "192.0.2.1", "192.88.99.1", "192.168.0.1", "198.18.0.1",
		"198.51.100.1", "203.0.113.1", "224.0.0.1", "240.0.0.1", "255.255.255.255", "::", "::1",
		"::ffff:127.0.0.1", "::ffff:8.8.8.8", "64:ff9b::a00:1", "2001::1", "2001:db8::1",
		"2002:7f00:1::1", "3fff::1", "fd00::1", "fe80::1%eth0", "ff02::1"} {
		t.Run(address, func(t *testing.T) {
			transport := attachmentTransport(func(context.Context, string, string) ([]netip.Addr, error) {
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
		transport := attachmentTransport(func(_ context.Context, network, host string) ([]netip.Addr, error) {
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

			transport := attachmentTransport(func(_ context.Context, network, query string) ([]netip.Addr, error) {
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
			data, failure := downloadAttachment(context.Background(), transport, "https://"+host+"/file")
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
	transport := attachmentTransport(func(_ context.Context, network, host string) ([]netip.Addr, error) {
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

func TestAttachmentImportNativeTransfer(t *testing.T) {
	ctx := context.Background()
	_, testSource, _, _ := runtime.Caller(0)
	repo := filepath.Join(filepath.Dir(testSource), "../../..")
	root := t.TempDir()
	helper := filepath.Join(repo, "agent", "artifact.py")
	body := bytes.Repeat([]byte{0, 1, 0x80, 0xff, '\n', 'x', 0, 4}, attachmentLimit/8)
	digest := fmt.Sprintf("%x", sha256.Sum256(body))
	var runCalls, downloadCalls atomic.Int32
	var devIdle, accessIdle atomic.Bool
	devIdle.Store(true)
	accessIdle.Store(true)
	devServer := httptest.NewServer(developmentServer(func() (bool, error) { return devIdle.Load(), nil },
		func(ctx context.Context, argv []string, stdin io.Reader) Out {
			runCalls.Add(1)
			if !reflect.DeepEqual(argv, []string{"/usr/bin/python3", "-I", "-B", "/repo/agent/artifact.py", "receive"}) {
				t.Error("unexpected receiver command")
				return nativeFailure("TEST_INVALID_COMMAND")
			}
			// Execute the real helper with only its artifact store relocated for the test.
			const program = `import runpy, sys
from pathlib import Path
source, build = sys.argv[1:]
helper = runpy.run_path(source)
helper["main"].__globals__["BUILD"] = Path(build)
sys.argv = [source, "receive"]
sys.exit(helper["main"]())`
			cmd := osexec.CommandContext(ctx, argv[0], "-I", "-B", "-c", program, helper, root)
			cmd.Stdin = stdin
			stdout, err := cmd.Output()
			if err != nil {
				t.Errorf("artifact helper failed: %v", err)
			}
			return Out{"ok": err == nil, "stdout": string(stdout)}
		}))
	defer devServer.Close()
	dev := &nativeISEProxy{url: devServer.URL + "/mcp", client: devServer.Client()}
	mgr := mcp.NewServer(&mcp.Implementation{Name: "test-access", Version: "1"}, nil)
	registerAttachmentImport(mgr, attachmentFixtureTransport(func(*http.Request) (*http.Response, error) {
		downloadCalls.Add(1)
		return &http.Response{StatusCode: 200, ContentLength: int64(len(body)),
			Body: io.NopCloser(bytes.NewReader(body))}, nil
	}), func(context.Context) Out {
		if !accessIdle.Load() {
			return nativeFailure("ENGINEERING_BUSY")
		}
		return Out{"ok": true}
	}, dev)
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
	if err != nil || len(list.Tools) != 1 {
		t.Fatalf("list tools: %v", err)
	}
	got, _ := json.Marshal(list.Tools[0])
	const want = `{
		"name":"artifact_import_file","title":"Import attachment",
		"description":"Import one ChatGPT attachment (up to 8 MiB) into the PanoLab artifact store.",
		"_meta":{"openai/fileParams":["file"]},
		"annotations":{"readOnlyHint":false,"idempotentHint":false,"destructiveHint":false,"openWorldHint":true},
		"inputSchema":{"type":"object","properties":{"file":{"type":"object",
			"properties":{"download_url":{"type":"string"},"file_id":{"type":"string"},"mime_type":{"type":"string"},"file_name":{"type":"string"}},
			"required":["download_url","file_id"],"additionalProperties":false}},"required":["file"],"additionalProperties":false}
	}`
	var gotJSON, wantJSON any
	if json.Unmarshal(got, &gotJSON) != nil || json.Unmarshal([]byte(want), &wantJSON) != nil || !reflect.DeepEqual(gotJSON, wantJSON) {
		t.Fatalf("unexpected serialized descriptor: %s", got)
	}
	file := Out{"download_url": fixtureAttachmentURL, "file_id": "fixture-private-id", "mime_type": "image/png"}
	call := func(args Out, wantFailure string) Out {
		t.Helper()
		res, err := session.CallTool(ctx, &mcp.CallToolParams{Name: "artifact_import_file", Arguments: args})
		if err != nil || res.IsError != (wantFailure != "") || len(res.Content) != 1 {
			t.Fatalf("unexpected call status: %v %v", res, err)
		}
		text := res.Content[0].(*mcp.TextContent).Text
		var fields Out
		if json.Unmarshal([]byte(text), &fields) != nil ||
			strings.Contains(text, "fixture-secret") || strings.Contains(text, "fixture-private-id") ||
			(wantFailure != "" && fields["error"] != wantFailure) {
			t.Fatalf("unexpected import result: %s", text)
		}
		return fields
	}
	call(Out{"file": Out{"download_url": fixtureAttachmentURL}}, "INVALID_ATTACHMENT")
	beginEngineering()
	call(Out{"file": file}, "ENGINEERING_BUSY")
	endEngineering()
	accessIdle.Store(false)
	call(Out{"file": file}, "ENGINEERING_BUSY")
	accessIdle.Store(true)
	if downloadCalls.Load() != 0 || runCalls.Load() != 0 {
		t.Fatal("invalid or busy Access requests attempted transfer")
	}
	devIdle.Store(false)
	call(Out{"file": file}, "ENGINEERING_BUSY")
	devIdle.Store(true)
	for _, invalid := range []Out{
		{"name": "bad.bin", "size": 1, "sha256": digest, "data": "AA=="},
		{"name": "bad.bin", "size": 2, "sha256": digest, "data": "AA=="},
		{"name": "bad.bin", "size": attachmentLimit + 1, "sha256": digest, "data": ""},
	} {
		reply, err := dev.rawCall(ctx, "dev_receive_artifact", invalid, 4096)
		if err != nil || reply["error"] != "ATTACHMENT_STORE_REJECTED" {
			t.Fatalf("bad digest or size accepted: %v %v", reply, err)
		}
	}
	if runCalls.Load() != 0 {
		t.Fatal("rejected receive invoked helper")
	}
	fields := call(Out{"file": file}, "")
	id, _ := fields["id"].(string)
	if !artifactDigest.MatchString(id) || fields["sha256"] != digest ||
		fields["size"] != float64(len(body)) || fields["name"] != "attachment.bin" {
		t.Fatalf("unexpected import metadata: %v", fields)
	}
	path := filepath.Join(root, "artifacts", id, "file-attachment.bin")
	published, err := os.ReadFile(path)
	if err != nil || !bytes.Equal(published, body) {
		t.Fatalf("published content mismatch: %v", err)
	}
	if retry := call(Out{"file": file}, ""); retry["id"] != id {
		t.Fatal("import retry changed artifact identity")
	}
	overLimit := make([]byte, attachmentLimit+8192)
	_, err = dev.rawCall(ctx, "dev_receive_artifact", Out{
		"name": "big.bin", "size": len(overLimit), "sha256": digest,
		"data": base64.StdEncoding.EncodeToString(overLimit),
	}, 4096)
	if err == nil || runCalls.Load() != 2 {
		t.Fatal("oversized RPC escaped the existing request limit")
	}
}
