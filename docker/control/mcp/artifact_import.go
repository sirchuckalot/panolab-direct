package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"os"
	"regexp"
	"strconv"
	"strings"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const attachmentHost = "files.oaiusercontent.com"
const attachmentBlobHost = "oaisdmntprwestus3x01.blob.core.windows.net"
const attachmentBlobHostUnnumbered = "oaisdmntprwestus3.blob.core.windows.net"
const attachmentLimit = devBitLimit

const artifactStreamPath = "/internal/artifact"
const attachmentBatchLimit = 32
const attachmentArgumentLimit = 512 << 10
const attachmentSpoolLimit = 24 << 20

type attachmentPolicy struct {
	public                bool
	hosts                 map[string]bool
	fileLimit, batchLimit int64
}

func defaultAttachmentPolicy() attachmentPolicy {
	return attachmentPolicy{hosts: map[string]bool{
		attachmentHost: true, attachmentBlobHost: true, attachmentBlobHostUnnumbered: true,
	}, fileLimit: 16 << 20, batchLimit: 64 << 20}
}

var dnsLabel = regexp.MustCompile(`^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$`)
var dnsFinalLabel = regexp.MustCompile(`[a-z]`)
var artifactBasename = regexp.MustCompile(`^[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}$`)
var artifactDigest = regexp.MustCompile(`^[a-f0-9]{64}$`)
var diagnosticHostname = regexp.MustCompile(`^[A-Za-z0-9.:-]{1,253}$`)
var positiveDecimal = regexp.MustCompile(`^[1-9][0-9]*$`)

func validAttachmentHost(host string) bool {
	labels := strings.Split(host, ".")
	if len(host) > 253 || len(labels) < 2 || !dnsFinalLabel.MatchString(labels[len(labels)-1]) {
		return false
	}
	for _, label := range labels {
		if !dnsLabel.MatchString(label) {
			return false
		}
	}
	return true
}

func (p attachmentPolicy) allows(host string) bool {
	return validAttachmentHost(host) && (p.public || p.hosts[host])
}

func configuredBytes(get func(string) (string, bool), key string, fallback, min, max int64) (int64, error) {
	raw, ok := get(key)
	if !ok {
		return fallback, nil
	}
	n, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || !positiveDecimal.MatchString(raw) || n < min || n > max {
		return 0, fmt.Errorf("invalid %s", key)
	}
	return n, nil
}

func attachmentFileLimit(get func(string) (string, bool)) (int64, error) {
	return configuredBytes(get, "PANOLAB_ARTIFACT_FILE_BYTES", 16<<20, 1, attachmentSpoolLimit)
}

func loadAttachmentPolicy(get func(string) (string, bool)) (attachmentPolicy, error) {
	policy := defaultAttachmentPolicy()
	if mode, ok := get("PANOLAB_ATTACHMENT_FETCH_POLICY"); ok {
		switch mode {
		case "exact":
		case "public-https":
			policy.public = true
		default:
			return policy, errors.New("invalid PANOLAB_ATTACHMENT_FETCH_POLICY")
		}
	}
	if raw, ok := get("PANOLAB_ATTACHMENT_HOSTS"); ok {
		hosts := strings.Split(raw, ",")
		if policy.public || len(hosts) > 64 {
			return policy, errors.New("invalid PANOLAB_ATTACHMENT_HOSTS")
		}
		policy.hosts = make(map[string]bool, len(hosts))
		for _, host := range hosts {
			if !validAttachmentHost(host) || policy.hosts[host] {
				return policy, errors.New("invalid PANOLAB_ATTACHMENT_HOSTS")
			}
			policy.hosts[host] = true
		}
	}
	var err error
	policy.fileLimit, err = attachmentFileLimit(get)
	if err != nil {
		return policy, err
	}
	policy.batchLimit, err = configuredBytes(get, "PANOLAB_ATTACHMENT_BATCH_BYTES", 64<<20, policy.fileLimit, 256<<20)
	return policy, err
}

type attachmentReceive struct {
	Name   string `json:"name"`
	Size   int    `json:"size"`
	SHA256 string `json:"sha256"`
	Data   string `json:"data"`
}

const attachmentFileSchema = `{
 "type":"object","properties":{
  "download_url":{"type":"string"},"file_id":{"type":"string"},
  "mime_type":{"type":"string"},"file_name":{"type":"string"}
 },"required":["download_url","file_id"],"additionalProperties":false
}`

type attachmentImporter struct {
	policy    attachmentPolicy
	transport http.RoundTripper
	admit     func(context.Context) Out
	dev       *http.Client
}

func (a attachmentImporter) register(s *mcp.Server) {
	openWorld, destructive := true, false
	for _, tool := range []struct {
		name, title, description, field, schema string
		batch                                   bool
	}{
		{"artifact_import_file", "Import attachment", "Import one ChatGPT attachment into the PanoLab artifact store.", "file", attachmentFileSchema, false},
		{"artifact_import_files", "Import attachments", "Import an ordered list of up to 32 ChatGPT attachments. Returns one result per input.", "files",
			`{"type":"array","minItems":1,"maxItems":32,"items":` + attachmentFileSchema + `}`, true},
	} {
		// The raw handler validates without allowing SDK schema errors to echo signed URLs.
		schema := fmt.Sprintf(`{"type":"object","properties":{%q:%s},"required":[%q],"additionalProperties":false}`, tool.field, tool.schema, tool.field)
		s.AddTool(&mcp.Tool{
			Name: tool.name, Title: tool.title, Description: tool.description,
			InputSchema: json.RawMessage(schema), Meta: mcp.Meta{"openai/fileParams": []string{tool.field}},
			Annotations: &mcp.ToolAnnotations{ReadOnlyHint: false, OpenWorldHint: &openWorld, DestructiveHint: &destructive},
		}, func(ctx context.Context, req *mcp.CallToolRequest) (*mcp.CallToolResult, error) {
			result := a.call(ctx, req.Params.Arguments, tool.field, tool.batch)
			body, err := json.Marshal(result)
			if err != nil {
				return nil, errors.New("ATTACHMENT_IMPORT_FAILED")
			}
			return &mcp.CallToolResult{Content: []mcp.Content{&mcp.TextContent{Text: string(body)}},
				StructuredContent: result, IsError: result["ok"] != true}, nil
		})
	}
}

func (a attachmentImporter) call(ctx context.Context, raw json.RawMessage, field string, batch bool) Out {
	var args map[string]json.RawMessage
	if len(raw) > attachmentArgumentLimit || json.Unmarshal(raw, &args) != nil || len(args) != 1 || args[field] == nil {
		return attachmentFailure("INVALID_ATTACHMENT", "")
	}
	files := []json.RawMessage{args[field]}
	if batch && (json.Unmarshal(args[field], &files) != nil || len(files) < 1 || len(files) > attachmentBatchLimit) {
		return attachmentFailure("INVALID_ATTACHMENT", "")
	}
	if !beginEngineering() {
		return attachmentFailure("ENGINEERING_BUSY", "")
	}
	defer endEngineering()
	ctx, cancel := context.WithTimeout(ctx, 5*time.Minute)
	defer cancel()
	admissionCtx, cancelAdmission := context.WithTimeout(ctx, 5*time.Second)
	state := a.admit(admissionCtx)
	cancelAdmission()
	if state["ok"] != true {
		if state["error"] == "ENGINEERING_BUSY" {
			return attachmentFailure("ENGINEERING_BUSY", "")
		}
		return attachmentFailure("ENGINEERING_STATE_UNAVAILABLE", "")
	}
	results := make([]Out, 0, len(files))
	remaining := a.policy.batchLimit
	allOK := true
	for index, file := range files {
		var result Out
		switch {
		case ctx.Err() != nil:
			result = attachmentFailure("ATTACHMENT_CANCELLED", "")
		case batch && remaining <= 0:
			result = attachmentFailure("ATTACHMENT_BATCH_LIMIT", "")
		default:
			var used int64
			result, used = a.importFile(ctx, file, remaining)
			remaining -= used
		}
		if !batch {
			return result
		}
		result["index"] = index
		allOK = allOK && result["ok"] == true
		results = append(results, result)
	}
	// A successfully processed batch keeps partial results visible even when
	// individual items fail. The caller can reselect just those items.
	return Out{"ok": true, "all_imported": allOK, "results": results}
}

func (a attachmentImporter) importFile(ctx context.Context, raw json.RawMessage, remaining int64) (Out, int64) {
	var file map[string]*string
	if json.Unmarshal(raw, &file) != nil || file["download_url"] == nil ||
		file["file_id"] == nil || *file["file_id"] == "" {
		return attachmentFailure("INVALID_ATTACHMENT", ""), 0
	}
	for key, value := range file {
		if value == nil || (key != "download_url" && key != "file_id" && key != "mime_type" && key != "file_name") {
			return attachmentFailure("INVALID_ATTACHMENT", ""), 0
		}
	}
	u, host, failure := a.policy.target(*file["download_url"])
	if failure != nil {
		return failure, 0
	}
	// A single bounded spool on the existing Access tmpfs gives Dev a known
	// size and independently computed digest before it reserves store quota.
	spool, err := os.CreateTemp("", "panolab-attachment-")
	if err != nil {
		return attachmentFailure("ATTACHMENT_SPOOL_FAILED", host), 0
	}
	defer spool.Close()
	if err := os.Remove(spool.Name()); err != nil {
		return attachmentFailure("ATTACHMENT_SPOOL_FAILED", host), 0
	}
	limit := min(a.policy.fileLimit, remaining)
	digest := sha256.New()
	size, code := fetchAttachment(ctx, a.transport, u, io.MultiWriter(spool, digest), limit)
	if code != "" {
		if code == "ATTACHMENT_TOO_LARGE" && limit < a.policy.fileLimit {
			code = "ATTACHMENT_BATCH_LIMIT"
		}
		return attachmentFailure(code, host), size
	}
	var preview [512]byte
	if _, err := spool.ReadAt(preview[:min(size, 512)], 0); err != nil {
		return attachmentFailure("ATTACHMENT_SPOOL_FAILED", host), size
	}
	if _, err := spool.Seek(0, io.SeekStart); err != nil {
		return attachmentFailure("ATTACHMENT_SPOOL_FAILED", host), size
	}
	var name string
	if file["file_name"] != nil {
		name = *file["file_name"]
	}
	name = attachmentName(name, preview[:min(size, 512)])
	sha := fmt.Sprintf("%x", digest.Sum(nil))
	reply, failureCode := sendAttachment(ctx, a.dev, spool, name, size, sha)
	if failureCode != "" {
		return attachmentFailure(failureCode, host), size
	}
	return reply, size
}

func sendAttachment(ctx context.Context, client *http.Client, body io.Reader, name string, size int64, sum string) (Out, string) {
	ctx, cancel := context.WithTimeout(ctx, 35*time.Second)
	defer cancel()
	if size == 0 {
		body = http.NoBody
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "http://localhost"+artifactStreamPath, body)
	if err != nil {
		return nil, "ATTACHMENT_STORE_REJECTED"
	}
	req.ContentLength = size
	req.Header.Set("X-Artifact-Name", name)
	req.Header.Set("X-Artifact-SHA256", sum)
	resp, err := client.Do(req)
	if err != nil {
		return nil, "ATTACHMENT_STORE_UNAVAILABLE"
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(io.LimitReader(resp.Body, 4097))
	var reply Out
	if err != nil || len(data) > 4096 || resp.StatusCode != http.StatusOK || json.Unmarshal(data, &reply) != nil {
		return nil, "ATTACHMENT_STORE_REJECTED"
	}
	if reply["ok"] != true {
		switch reply["error"] {
		case "ENGINEERING_BUSY":
			return nil, "ENGINEERING_BUSY"
		case "ATTACHMENT_STORE_QUOTA":
			return nil, "ATTACHMENT_STORE_QUOTA"
		case "ATTACHMENT_STORE_FILE_LIMIT":
			return nil, "ATTACHMENT_STORE_FILE_LIMIT"
		}
		return nil, "ATTACHMENT_STORE_REJECTED"
	}
	id, _ := reply["id"].(string)
	manifest, _ := json.Marshal(Out{"name": name, "sha256": sum, "size": size})
	if id != fmt.Sprintf("%x", sha256.Sum256(manifest)) || reply["name"] != name || reply["sha256"] != sum || reply["size"] != float64(size) {
		return nil, "ATTACHMENT_STORE_REJECTED"
	}
	return Out{"ok": true, "id": id, "name": name, "size": size, "sha256": sum}, ""
}

type attachmentDiagnostic struct{ stage, reason, action string }

var attachmentDiagnostics = map[string]attachmentDiagnostic{
	"INVALID_ATTACHMENT":            {"input", "invalid attachment binding", "Select the original file or a valid file list."},
	"INVALID_ATTACHMENT_URL":        {"policy", "expected an HTTPS URL without userinfo or fragment", "Reselect the attachment or stage the original."},
	"ATTACHMENT_HOST_REJECTED":      {"policy", "host or HTTPS port excluded by attachment policy", "Ask the owner to review the exact hostname or stage the original."},
	"ATTACHMENT_DNS_FAILED":         {"dns", "no DNS answers", "Check owner-side resolver and egress configuration."},
	"ATTACHMENT_ADDRESS_REJECTED":   {"dns", "DNS resolved to an ineligible address", "Stage the original or ask the owner to verify DNS and routing."},
	"ATTACHMENT_DOWNLOAD_FAILED":    {"download", "connection, TLS, or response transfer failed", "Reselect the file and verify owner-side HTTPS egress if the failure persists."},
	"ATTACHMENT_DOWNLOAD_REJECTED":  {"download", "upstream response was not a complete identity-encoded HTTP 200", "Reselect the original to refresh its temporary URL or stage it."},
	"ATTACHMENT_TOO_LARGE":          {"download", "file exceeds configured attachment byte limit", "Ask the owner to review file bounds."},
	"ATTACHMENT_BATCH_LIMIT":        {"download", "batch exceeds configured aggregate byte limit", "Retry failed items within the configured batch byte limit."},
	"ATTACHMENT_SPOOL_FAILED":       {"download", "Access temporary storage unavailable", "Ask the owner to check Access tmpfs capacity."},
	"ATTACHMENT_STORE_QUOTA":        {"store", "artifact store quota exceeded", "Ask the owner to inspect retained artifacts and quota."},
	"ATTACHMENT_STORE_FILE_LIMIT":   {"store", "file exceeds Dev's configured admission limit", "Check that Access and Dev file bounds match."},
	"ATTACHMENT_STORE_REJECTED":     {"store", "Dev did not verify and publish the transfer", "Inspect Dev and retry the original."},
	"ATTACHMENT_STORE_UNAVAILABLE":  {"store", "Dev transfer route unavailable", "Check that Access and Dev are running matching revisions."},
	"ATTACHMENT_CANCELLED":          {"admission", "request deadline or cancellation reached", "Inspect existing results before retrying failed items."},
	"ENGINEERING_BUSY":              {"admission", "engineering lane busy", "Retry after the current engineering operation finishes."},
	"ENGINEERING_STATE_UNAVAILABLE": {"admission", "engineering state unavailable", "Check lab status before retrying."},
}

func attachmentFailure(code, host string) Out {
	detail := attachmentDiagnostics[code]
	correlation := rand.Text()
	result := Out{"ok": false, "error": code, "code": code, "stage": detail.stage,
		"reason": detail.reason, "action": detail.action, "correlation_id": correlation}
	if diagnosticHostname.MatchString(host) {
		result["host"] = host
	}
	encoded, _ := json.Marshal(result)
	log.Printf("attachment_rejection %s", encoded)
	return result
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

func (p attachmentPolicy) target(raw string) (*url.URL, string, Out) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, "", attachmentFailure("INVALID_ATTACHMENT_URL", "")
	}
	host := u.Hostname()
	if u.Scheme != "https" || u.User != nil || u.Opaque != "" || host == "" || strings.Contains(raw, "#") {
		return nil, host, attachmentFailure("INVALID_ATTACHMENT_URL", host)
	}
	if !p.allows(strings.ToLower(host)) || (u.Host != host && u.Host != host+":443") {
		return nil, host, attachmentFailure("ATTACHMENT_HOST_REJECTED", host)
	}
	return u, host, nil
}

var attachmentDNSFailure = errors.New("attachment DNS lookup failed")
var attachmentAddressRejected = errors.New("attachment DNS address rejected")

func fetchAttachment(ctx context.Context, transport http.RoundTripper, u *url.URL, out io.Writer, limit int64) (int64, string) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, u.String(), nil)
	if err != nil {
		return 0, "INVALID_ATTACHMENT_URL"
	}
	req.Header.Set("Accept-Encoding", "identity")
	client := http.Client{
		Transport: transport, Timeout: 20 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	resp, err := client.Do(req)
	if err != nil {
		switch {
		case errors.Is(err, attachmentDNSFailure):
			return 0, "ATTACHMENT_DNS_FAILED"
		case errors.Is(err, attachmentAddressRejected):
			return 0, "ATTACHMENT_ADDRESS_REJECTED"
		default:
			return 0, "ATTACHMENT_DOWNLOAD_FAILED"
		}
	}
	defer resp.Body.Close()
	encoding := resp.Header.Values("Content-Encoding")
	if resp.StatusCode != http.StatusOK || resp.Uncompressed ||
		(len(encoding) != 0 && (len(encoding) != 1 || !strings.EqualFold(encoding[0], "identity"))) {
		return 0, "ATTACHMENT_DOWNLOAD_REJECTED"
	}
	if resp.ContentLength > limit {
		return 0, "ATTACHMENT_TOO_LARGE"
	}
	size, err := io.Copy(out, io.LimitReader(resp.Body, limit+1))
	if size > limit {
		return size, "ATTACHMENT_TOO_LARGE"
	}
	if err != nil || (resp.ContentLength >= 0 && resp.ContentLength != size) {
		return size, "ATTACHMENT_DOWNLOAD_FAILED"
	}
	return size, ""
}

var globalIPv6 = netip.MustParsePrefix("2000::/3")

// Reject special-purpose and transitional ranges in addition to the address
// classes covered by netip. Only current global unicast IPv6 space is eligible.
var attachmentDeniedNetworks = [...]netip.Prefix{
	netip.MustParsePrefix("0.0.0.0/8"),
	netip.MustParsePrefix("100.64.0.0/10"),
	// Azure's virtual platform endpoint is publicly numbered.
	netip.MustParsePrefix("168.63.129.16/32"),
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

func (p attachmentPolicy) transport(resolve func(context.Context, string, string) ([]netip.Addr, error),
	dial func(context.Context, string, string) (net.Conn, error)) *http.Transport {
	return &http.Transport{
		DisableCompression: true, DisableKeepAlives: true,
		TLSHandshakeTimeout: 5 * time.Second, MaxResponseHeaderBytes: 32 << 10,
		DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
			host, port, err := net.SplitHostPort(address)
			if err != nil || network != "tcp" || port != "443" ||
				!p.allows(strings.ToLower(host)) || address != net.JoinHostPort(host, port) {
				return nil, errors.New("attachment destination rejected")
			}
			ips, err := resolve(ctx, "ip", strings.ToLower(host)+".")
			if err != nil || len(ips) == 0 {
				return nil, attachmentDNSFailure
			}
			for _, ip := range ips {
				if !publicAttachmentIP(ip) {
					return nil, attachmentAddressRejected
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

func receiveArtifactStream(r *http.Request, run func(context.Context, []string, io.Reader) Out, fileLimit int64) Out {
	name, sum, size := r.Header.Get("X-Artifact-Name"), r.Header.Get("X-Artifact-SHA256"), r.ContentLength
	if r.Method != http.MethodPost || len(r.TransferEncoding) != 0 || size < 0 ||
		!artifactBasename.MatchString(name) || !artifactDigest.MatchString(sum) {
		return nativeFailure("ATTACHMENT_STORE_REJECTED")
	}
	if size > fileLimit {
		return nativeFailure("ATTACHMENT_STORE_FILE_LIMIT")
	}
	metadata, _ := json.Marshal(Out{"name": name, "size": size, "sha256": sum})
	ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
	defer cancel()
	input := io.MultiReader(bytes.NewReader(append(metadata, '\n')), r.Body)
	result := run(ctx, []string{"/usr/bin/python3", "-I", "-B", "/repo/agent/artifact.py", "receive-stream"}, input)
	stdout, _ := result["stdout"].(string)
	var reply Out
	if json.Unmarshal([]byte(stdout), &reply) != nil {
		return nativeFailure("ATTACHMENT_STORE_REJECTED")
	}
	if reply["error"] == "ATTACHMENT_STORE_QUOTA" {
		return nativeFailure("ATTACHMENT_STORE_QUOTA")
	}
	id, _ := reply["id"].(string)
	if result["ok"] != true || !artifactDigest.MatchString(id) || reply["name"] != name ||
		reply["sha256"] != sum || reply["size"] != float64(size) {
		return nativeFailure("ATTACHMENT_STORE_REJECTED")
	}
	return Out{"ok": true, "id": id, "name": name, "size": size, "sha256": sum}
}
