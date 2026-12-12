package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func TestManagerIngressConfiguration(t *testing.T) {
	for _, tc := range []struct {
		name, mode       string
		configured       bool
		fileOK           bool
		wantSocket       bool
		wantRead, wantOK bool
	}{
		{name: "default legacy", fileOK: true, wantRead: true, wantOK: true},
		{name: "explicit legacy", mode: "legacy", configured: true, fileOK: true, wantRead: true, wantOK: true},
		{name: "missing bearer", wantRead: true},
		{name: "unix without bearer", mode: "unix", configured: true, wantSocket: true, wantOK: true},
		{name: "unknown", mode: "tcp", configured: true},
		{name: "explicit empty", configured: true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			read := false
			ingress, err := managerIngressFromEnvironment(func(key string) (string, bool) {
				if key != "PANOLAB_MANAGER_INGRESS" {
					t.Fatalf("unexpected key %q", key)
				}
				return tc.mode, tc.configured
			}, func(path string) ([]byte, error) {
				read = true
				if path != "/run/secrets/mcp-bearer" {
					t.Fatalf("unexpected path %q", path)
				}
				if !tc.fileOK {
					return nil, os.ErrNotExist
				}
				return []byte("Bearer " + strings.Repeat("x", 32)), nil
			})
			if (err == nil) != tc.wantOK || ingress.socketOnly != tc.wantSocket || read != tc.wantRead {
				t.Fatalf("socket=%t read=%t error=%v", ingress.socketOnly, read, err)
			}
		})
	}
}

func TestLegacyManagerIngressRequiresBearer(t *testing.T) {
	ingress := managerIngress{bearer: []byte("Bearer fixture")}
	handler := ingress.handler(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	}))
	for header, want := range map[string]int{
		"": http.StatusUnauthorized, "Bearer wrong": http.StatusUnauthorized, "Bearer fixture": http.StatusNoContent,
	} {
		r := httptest.NewRequest(http.MethodPost, "/mcp", nil)
		r.Header.Set("Authorization", header)
		w := httptest.NewRecorder()
		handler.ServeHTTP(w, r)
		if w.Code != want {
			t.Errorf("header %q returned %d, want %d", header, w.Code, want)
		}
	}
}

func TestUnixManagerIngress(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "socket")
	if err := os.Mkdir(dir, 0750); err != nil {
		t.Fatal(err)
	}
	ingress := managerIngress{socketOnly: true}
	if _, err := ingress.listen(dir); err == nil {
		t.Fatal("accepted directory without setgid")
	}
	if err := os.Chmod(dir, os.ModeSetgid|0750); err != nil {
		t.Fatal(err)
	}
	link := filepath.Join(filepath.Dir(dir), "link")
	if err := os.Symlink(dir, link); err != nil {
		t.Fatal(err)
	}
	if _, err := ingress.listen(link); err == nil {
		t.Fatal("accepted a symlink as the socket directory")
	}
	listener, err := ingress.listen(dir)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	if listener.Addr().Network() != "unix" {
		t.Fatalf("unexpected network %q", listener.Addr().Network())
	}

	path := filepath.Join(dir, "manager.sock")
	info, err := os.Lstat(path)
	if err != nil || info.Mode() != os.ModeSocket|0660 {
		t.Fatalf("unexpected socket: %v, %v", info, err)
	}
	if _, err := ingress.listen(dir); err == nil {
		t.Fatal("replaced an existing socket")
	}
	mcpServer := mcp.NewServer(&mcp.Implementation{Name: "panolab-manager"}, nil)
	mcp.AddTool(mcpServer, &mcp.Tool{Name: "proof_status"},
		func(context.Context, *mcp.CallToolRequest, Empty) (*mcp.CallToolResult, Out, error) {
			return nil, Out{"ok": true}, nil
		})
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return mcpServer },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true})
	server := &http.Server{Handler: ingress.handler(handler)}
	t.Cleanup(func() { server.Close() })
	go func() { _ = server.Serve(listener) }()

	transport := &http.Transport{DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "unix", path)
	}}
	t.Cleanup(transport.CloseIdleConnections)
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	client := mcp.NewClient(&mcp.Implementation{Name: "socket-proof"}, nil)
	session, err := client.Connect(ctx, &mcp.StreamableClientTransport{
		Endpoint: "http://localhost/mcp", HTTPClient: &http.Client{Transport: transport},
	}, nil)
	if err != nil {
		t.Fatal(err)
	}
	tools, err := session.ListTools(ctx, nil)
	if err != nil || len(tools.Tools) != 1 || tools.Tools[0].Name != "proof_status" {
		t.Fatalf("list tools: %v, %v", tools, err)
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	if err := server.Close(); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("socket survived close: %v", err)
	}
}

func TestManagerSocketRecovery(t *testing.T) {
	for _, kind := range []string{"stale", "active", "foreign", "regular", "symlink"} {
		t.Run(kind, func(t *testing.T) {
			dir := t.TempDir()
			if err := os.Chmod(dir, os.ModeSetgid|0750); err != nil {
				t.Fatal(err)
			}
			path := filepath.Join(dir, "manager.sock")
			switch kind {
			case "regular":
				if err := os.WriteFile(path, []byte("keep"), 0600); err != nil {
					t.Fatal(err)
				}
			case "symlink":
				if err := os.Symlink("absent", path); err != nil {
					t.Fatal(err)
				}
			default:
				listener, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
				if err != nil {
					t.Fatal(err)
				}
				listener.SetUnlinkOnClose(false)
				t.Cleanup(func() { listener.Close() })
				if kind != "active" {
					if err := listener.Close(); err != nil {
						t.Fatal(err)
					}
				}
			}
			before, err := os.Lstat(path)
			if err != nil {
				t.Fatal(err)
			}
			if kind == "foreign" {
				// Exercise the same ownership comparison without requiring chown.
				err = removeStaleManagerSocket(path, uint32(os.Geteuid())+1)
			} else {
				var listener net.Listener
				listener, err = (managerIngress{socketOnly: true}).listen(dir)
				if listener != nil {
					defer listener.Close()
				}
			}
			if kind == "stale" {
				if err != nil {
					t.Fatalf("stale socket was not recovered: %v", err)
				}
				conn, err := net.DialTimeout("unix", path, time.Second)
				if err != nil {
					t.Fatal(err)
				}
				conn.Close()
				return
			}
			after, statErr := os.Lstat(path)
			if err == nil || statErr != nil || !os.SameFile(before, after) {
				t.Fatalf("expected original path and refusal: listen=%v stat=%v", err, statErr)
			}
		})
	}
}
