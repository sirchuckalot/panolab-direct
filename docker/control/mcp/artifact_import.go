package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"regexp"
	"strings"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const attachmentHost = "files.oaiusercontent.com"
const attachmentBlobHost = "oaisdmntprwestus3x01.blob.core.windows.net"
const attachmentBlobHostUnnumbered = "oaisdmntprwestus3.blob.core.windows.net"
const attachmentLimit = devBitLimit

func allowedAttachmentHost(host string) bool {
	return host == attachmentHost || host == attachmentBlobHost || host == attachmentBlobHostUnnumbered
}

var artifactBasename = regexp.MustCompile(`^[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}$`)
var artifactDigest = regexp.MustCompile(`^[a-f0-9]{64}$`)
var diagnosticHostname = regexp.MustCompile(`^[A-Za-z0-9.-]{1,253}$`)

type attachmentReceive struct {
	Name   string `json:"name"`
	Size   int    `json:"size"`
	SHA256 string `json:"sha256"`
	Data   string `json:"data"`
}

func registerAttachmentImport(s *mcp.Server, transport http.RoundTripper,
	admit func(context.Context) Out, dev *nativeISEProxy) {
	openWorld, destructive := true, false
	// Validate raw arguments here so malformed file inputs receive a fixed error
	// without an SDK validation error that might quote a credential-bearing value.
	s.AddTool(&mcp.Tool{
		Name: "artifact_import_file", Title: "Import attachment",
		Description: "Import one ChatGPT attachment (up to 8 MiB) into the PanoLab artifact store.",
		InputSchema: json.RawMessage(`{
			"type":"object",
			"properties":{"file":{
				"type":"object",
				"properties":{
					"download_url":{"type":"string"},
					"file_id":{"type":"string"},
					"mime_type":{"type":"string"},
					"file_name":{"type":"string"}
				},
				"required":["download_url","file_id"],
				"additionalProperties":false
			}},
			"required":["file"],
			"additionalProperties":false
		}`),
		Meta: mcp.Meta{"openai/fileParams": []string{"file"}},
		Annotations: &mcp.ToolAnnotations{
			ReadOnlyHint: false, OpenWorldHint: &openWorld, DestructiveHint: &destructive,
		},
	}, func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
		var args map[string]map[string]*string
		result := nativeFailure("INVALID_ATTACHMENT")
		if json.Unmarshal(req.Params.Arguments, &args) == nil && len(args) == 1 {
			file := args["file"]
			valid := file["download_url"] != nil && file["file_id"] != nil && *file["file_id"] != ""
			for key, value := range file {
				if value == nil || (key != "download_url" && key != "file_id" && key != "mime_type" && key != "file_name") {
					valid = false
				}
			}
			if valid {
				var name string
				if candidate := file["file_name"]; candidate != nil {
					name = *candidate
				}
				result = importAttachment(ctx, transport, admit, dev, *file["download_url"], name)
			}
		}
		body, err := json.Marshal(result)
		if err != nil {
			return nil, errors.New("ATTACHMENT_IMPORT_FAILED")
		}
		return &mcp.CallToolResult{
			Content: []mcp.Content{&mcp.TextContent{Text: string(body)}},
			IsError: result["ok"] != true,
		}, nil
	})
}

func importAttachment(ctx context.Context, transport http.RoundTripper, admit func(context.Context) Out,
	dev *nativeISEProxy, rawURL, name string) Out {
	if !beginEngineering() {
		return nativeFailure("ENGINEERING_BUSY")
	}
	defer endEngineering()
	admissionCtx, cancel := context.WithTimeout(ctx, 5*time.Second)
	state := admit(admissionCtx)
	cancel()
	if state["ok"] != true {
		return state
	}
	data, failure := downloadAttachment(ctx, transport, rawURL)
	if failure != nil {
		return failure
	}
	name = attachmentName(name, data)
	digest := fmt.Sprintf("%x", sha256.Sum256(data))
	receiveCtx, cancel := context.WithTimeout(ctx, 35*time.Second)
	defer cancel()
	reply, err := dev.rawCall(receiveCtx, "dev_receive_artifact", Out{
		"name": name, "size": len(data), "sha256": digest, "data": base64.StdEncoding.EncodeToString(data),
	}, 4096)
	if err == nil && reply["error"] == "ENGINEERING_BUSY" {
		return nativeFailure("ENGINEERING_BUSY")
	}
	id, _ := reply["id"].(string)
	if err != nil || reply["ok"] != true || !artifactDigest.MatchString(id) ||
		reply["name"] != name || reply["sha256"] != digest || reply["size"] != float64(len(data)) {
		return nativeFailure("ATTACHMENT_STORE_REJECTED")
	}
	return Out{"ok": true, "id": id, "name": name, "size": len(data), "sha256": digest}
}

func attachmentName(name string, data []byte) string {
	name = strings.ReplaceAll(name, " ", "_")
	if artifactBasename.MatchString(name) {
		return name
	}
	switch http.DetectContentType(data) {
	case "image/png":
		return "attachment.png"
	case "image/jpeg":
		return "attachment.jpg"
	case "image/webp":
		return "attachment.webp"
	case "image/gif":
		return "attachment.gif"
	default:
		return "attachment.bin"
	}
}

func downloadAttachment(ctx context.Context, transport http.RoundTripper, rawURL string) ([]byte, Out) {
	u, err := url.Parse(rawURL)
	if err != nil || u.Scheme != "https" || u.User != nil || u.Opaque != "" ||
		u.Host == "" || strings.Contains(rawURL, "#") {
		return nil, nativeFailure("INVALID_ATTACHMENT_URL")
	}
	host := u.Hostname()
	if !allowedAttachmentHost(host) || (u.Host != host && u.Host != host+":443") {
		failure := nativeFailure("ATTACHMENT_HOST_REJECTED")
		if diagnosticHostname.MatchString(host) {
			failure["host"] = host
		}
		return nil, failure
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u.String(), nil)
	if err != nil {
		return nil, nativeFailure("INVALID_ATTACHMENT_URL")
	}
	req.Header.Set("Accept-Encoding", "identity")
	client := http.Client{
		Transport: transport, Timeout: 20 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	resp, err := client.Do(req)
	if err != nil {
		return nil, nativeFailure("ATTACHMENT_DOWNLOAD_FAILED")
	}
	defer resp.Body.Close()
	encoding := resp.Header.Values("Content-Encoding")
	if resp.StatusCode != http.StatusOK || resp.Uncompressed ||
		(len(encoding) != 0 && (len(encoding) != 1 || !strings.EqualFold(encoding[0], "identity"))) {
		return nil, nativeFailure("ATTACHMENT_DOWNLOAD_REJECTED")
	}
	if resp.ContentLength > attachmentLimit {
		return nil, nativeFailure("ATTACHMENT_TOO_LARGE")
	}
	data, err := io.ReadAll(io.LimitReader(resp.Body, attachmentLimit+1))
	if err != nil {
		return nil, nativeFailure("ATTACHMENT_DOWNLOAD_FAILED")
	}
	if len(data) > attachmentLimit {
		return nil, nativeFailure("ATTACHMENT_TOO_LARGE")
	}
	if resp.ContentLength >= 0 && resp.ContentLength != int64(len(data)) {
		return nil, nativeFailure("ATTACHMENT_DOWNLOAD_FAILED")
	}
	return data, nil
}

var globalIPv6 = netip.MustParsePrefix("2000::/3")

// Reject special-purpose and transitional ranges in addition to the address
// classes covered by netip. Only current global unicast IPv6 space is eligible.
var attachmentDeniedNetworks = [...]netip.Prefix{
	netip.MustParsePrefix("0.0.0.0/8"),
	netip.MustParsePrefix("100.64.0.0/10"),
	netip.MustParsePrefix("192.0.0.0/24"),
	netip.MustParsePrefix("192.0.2.0/24"),
	netip.MustParsePrefix("192.31.196.0/24"),
	netip.MustParsePrefix("192.52.193.0/24"),
	netip.MustParsePrefix("192.88.99.0/24"),
	netip.MustParsePrefix("192.175.48.0/24"),
	netip.MustParsePrefix("198.18.0.0/15"),
	netip.MustParsePrefix("198.51.100.0/24"),
	netip.MustParsePrefix("203.0.113.0/24"),
	netip.MustParsePrefix("240.0.0.0/4"),
	netip.MustParsePrefix("2001::/23"),
	netip.MustParsePrefix("2001:db8::/32"),
	netip.MustParsePrefix("2002::/16"),
	netip.MustParsePrefix("2620:4f:8000::/48"),
	netip.MustParsePrefix("3ffe::/16"),
	netip.MustParsePrefix("3fff::/20"),
}

func publicAttachmentIP(ip netip.Addr) bool {
	if !ip.IsGlobalUnicast() || ip.IsPrivate() || ip.Is4In6() || ip.Zone() != "" ||
		(ip.Is6() && !globalIPv6.Contains(ip)) {
		return false
	}
	for _, blocked := range attachmentDeniedNetworks {
		if blocked.Contains(ip) {
			return false
		}
	}
	return true
}

func attachmentTransport(resolve func(context.Context, string, string) ([]netip.Addr, error),
	dial func(context.Context, string, string) (net.Conn, error)) *http.Transport {
	return &http.Transport{
		DisableCompression: true, DisableKeepAlives: true,
		TLSHandshakeTimeout: 5 * time.Second, MaxResponseHeaderBytes: 32 << 10,
		DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
			host, port, err := net.SplitHostPort(address)
			if err != nil || network != "tcp" || port != "443" ||
				!allowedAttachmentHost(host) || address != net.JoinHostPort(host, port) {
				return nil, errors.New("attachment destination rejected")
			}
			ips, err := resolve(ctx, "ip", host+".")
			if err != nil || len(ips) == 0 {
				return nil, errors.New("attachment DNS lookup failed")
			}
			for _, ip := range ips {
				if !publicAttachmentIP(ip) {
					return nil, errors.New("attachment DNS address rejected")
				}
			}
			for _, ip := range ips {
				// The transport still sees the original HTTPS hostname and uses
				// it for SNI and certificate verification.
				conn, err := dial(ctx, network, net.JoinHostPort(ip.String(), "443"))
				if err == nil {
					return conn, nil
				}
			}
			return nil, errors.New("attachment connection failed")
		},
	}
}

func receiveAttachment(ctx context.Context, run func(context.Context, []string, io.Reader) Out, in attachmentReceive) Out {
	rejected := nativeFailure("ATTACHMENT_STORE_REJECTED")
	if !artifactBasename.MatchString(in.Name) || !artifactDigest.MatchString(in.SHA256) ||
		in.Size < 0 || in.Size > attachmentLimit || len(in.Data) != base64.StdEncoding.EncodedLen(in.Size) {
		return rejected
	}
	data, err := base64.StdEncoding.Strict().DecodeString(in.Data)
	if err != nil || len(data) != in.Size || fmt.Sprintf("%x", sha256.Sum256(data)) != in.SHA256 {
		return rejected
	}
	metadata, err := json.Marshal(Out{"name": in.Name, "size": in.Size, "sha256": in.SHA256})
	if err != nil {
		return rejected
	}
	input := io.MultiReader(bytes.NewReader(append(metadata, '\n')), bytes.NewReader(data))
	result := run(ctx, []string{"/usr/bin/python3", "-I", "-B", "/repo/agent/artifact.py", "receive"}, input)
	stdout, _ := result["stdout"].(string)
	var artifact Out
	if result["ok"] != true || json.Unmarshal([]byte(stdout), &artifact) != nil {
		return rejected
	}
	id, _ := artifact["id"].(string)
	if !artifactDigest.MatchString(id) || artifact["name"] != in.Name ||
		artifact["size"] != float64(in.Size) || artifact["sha256"] != in.SHA256 {
		return rejected
	}
	return Out{"ok": true, "id": id, "name": in.Name, "size": in.Size, "sha256": in.SHA256}
}
