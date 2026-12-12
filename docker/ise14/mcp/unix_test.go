package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func TestISEUnixSocketLifecycle(t *testing.T) {
	dir := iseUnixTestDirectory(t)
	path := filepath.Join(dir, "ise.sock")

	stale, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		t.Fatal(err)
	}
	if listener, err := listenISEUnix(dir); err == nil {
		listener.Close()
		t.Fatal("replaced active socket")
	}
	stale.SetUnlinkOnClose(false)
	if err := stale.Close(); err != nil {
		t.Fatal(err)
	}

	listener, err := listenISEUnix(dir)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	info, err := os.Lstat(path)
	if err != nil || info.Mode() != os.ModeSocket|0600 {
		t.Fatalf("unexpected socket metadata: %v, %v", info, err)
	}
	if second, err := listenISEUnix(dir); err == nil {
		second.Close()
		t.Fatal("duplicate listener acquired the directory")
	}
	if err := listener.Close(); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("socket remained after close: %v", err)
	}
}

func TestISEUnixRejectsUnsafePaths(t *testing.T) {
	for _, name := range []string{"directory mode", "directory symlink", "socket symlink", "regular file", "missing directory"} {
		t.Run(name, func(t *testing.T) {
			dir := iseUnixTestDirectory(t)
			path := filepath.Join(dir, "ise.sock")
			var err error
			switch name {
			case "directory mode":
				err = os.Chmod(dir, 0750)
			case "directory symlink":
				link := filepath.Join(dir, "alias")
				err = os.Symlink(dir, link)
				dir = link
			case "socket symlink":
				err = os.Symlink("missing", path)
			case "regular file":
				err = os.WriteFile(path, []byte("preserve"), 0600)
			case "missing directory":
				dir = filepath.Join(dir, "missing")
			}
			if err != nil {
				t.Fatal(err)
			}
			if listener, err := listenISEUnix(dir); err == nil {
				listener.Close()
				t.Fatal("accepted unsafe path")
			}
			if name == "socket symlink" || name == "regular file" {
				info, err := os.Lstat(path)
				if err != nil || (name == "socket symlink" && info.Mode().Type() != os.ModeSymlink) ||
					(name == "regular file" && !info.Mode().IsRegular()) {
					t.Fatalf("existing entry was altered: %v, %v", info, err)
				}
			}
		})
	}
}

func iseUnixTestDirectory(t *testing.T) string {
	t.Helper()
	dir, err := os.MkdirTemp("", "ise-worker-")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { os.RemoveAll(dir) })
	return dir
}

func TestISEUnixToolchain(t *testing.T) {
	dir := iseUnixTestDirectory(t)
	t.Setenv("XILINXD_LICENSE_FILE", filepath.Join(dir, "absent-license"))
	listener, err := listenISEUnix(dir)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })

	worker := mcp.NewServer(&mcp.Implementation{Name: "ise-fixture", Version: "1"}, nil)
	mcp.AddTool(worker, &mcp.Tool{Name: "toolchain_info"}, toolchain)
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return worker },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true})
	server := &http.Server{Handler: iseUnixHandler(handler)}
	done := make(chan error, 1)
	go func() { done <- server.Serve(listener) }()
	t.Cleanup(func() {
		server.Close()
		if err := <-done; !errors.Is(err, http.ErrServerClosed) {
			t.Error(err)
		}
	})

	transport := &http.Transport{DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "unix", listener.Addr().String())
	}}
	t.Cleanup(transport.CloseIdleConnections)
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "1"}, nil)
	session, err := client.Connect(t.Context(), &mcp.StreamableClientTransport{
		Endpoint: "http://localhost/mcp", HTTPClient: &http.Client{Transport: transport},
		MaxRetries: -1, DisableStandaloneSSE: true,
	}, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { session.Close() })
	reply, err := session.CallTool(t.Context(), &mcp.CallToolParams{Name: "toolchain_info"})
	if err != nil {
		t.Fatal(err)
	}
	data, ok := reply.StructuredContent.(map[string]any)
	if reply.IsError || !ok || data["toolchain_version"] != "ISE 14.7" ||
		data["license_validation_status"] != "unavailable" || data["programming_supported"] != false {
		t.Fatalf("unexpected MCP toolchain response: %+v", reply)
	}
}
