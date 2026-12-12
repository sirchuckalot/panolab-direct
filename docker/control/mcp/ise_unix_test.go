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

func TestNativeISEUnixToolchain(t *testing.T) {
	s := mcp.NewServer(&mcp.Implementation{Name: "ise-fixture", Version: "1"}, nil)
	mcp.AddTool(s, &mcp.Tool{Name: "toolchain_info"}, func(context.Context, *mcp.CallToolRequest, Empty) (*mcp.CallToolResult, Out, error) {
		return nil, Out{
			"vendor": "Xilinx", "toolchain_version": "ISE 14.7", "programming_supported": false,
			"license_available": false, "ise_available": false, "profiles": []string{"ise14-implementation"},
			"instance_id": "private-fixture",
		}, nil
	})
	mcpHandler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return s },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true})
	proxy, path := nativeISEUnixFixture(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/mcp" || len(r.Header.Values("Authorization")) != 0 {
			http.Error(w, "unexpected request", http.StatusBadRequest)
			return
		}
		mcpHandler.ServeHTTP(w, r)
	}))
	got, err := proxy.call(t.Context(), "toolchain_info", Out{})
	if err != nil || got["ok"] != true || got["version"] != "ISE 14.7" ||
		got["license_validation_status"] != "unavailable" || got["instance_id"] != nil {
		t.Fatalf("toolchain projection = %v, %v", got, err)
	}
	t.Run("socket mode", func(t *testing.T) {
		if err := os.Chmod(path, 0660); err != nil {
			t.Fatal(err)
		}
		assertNativeISEUnixUnavailable(t, proxy)
		if err := os.Chmod(path, 0600); err != nil {
			t.Fatal(err)
		}
	})
	t.Run("directory mode", func(t *testing.T) {
		if err := os.Chmod(filepath.Dir(path), 0750); err != nil {
			t.Fatal(err)
		}
		assertNativeISEUnixUnavailable(t, proxy)
		if err := os.Chmod(filepath.Dir(path), 0700); err != nil {
			t.Fatal(err)
		}
	})
	t.Run("directory symlink", func(t *testing.T) {
		link := filepath.Join(filepath.Dir(path), "alias")
		if err := os.Symlink(filepath.Dir(path), link); err != nil {
			t.Fatal(err)
		}
		assertNativeISEUnixUnavailable(t, newNativeISEUnixProxy(filepath.Join(link, "ise.sock")))
	})
	t.Run("socket symlink", func(t *testing.T) {
		link := filepath.Join(filepath.Dir(path), "alias.sock")
		if err := os.Symlink(path, link); err != nil {
			t.Fatal(err)
		}
		assertNativeISEUnixUnavailable(t, newNativeISEUnixProxy(link))
	})
	t.Run("missing socket", func(t *testing.T) {
		assertNativeISEUnixUnavailable(t, newNativeISEUnixProxy(filepath.Join(filepath.Dir(path), "missing.sock")))
	})
}

func TestNativeISEUnixRedirect(t *testing.T) {
	redirected := make(chan struct{}, 1)
	proxy, _ := nativeISEUnixFixture(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/mcp" {
			http.Redirect(w, r, "/other", http.StatusTemporaryRedirect)
			return
		}
		redirected <- struct{}{}
		w.WriteHeader(http.StatusOK)
	}))
	assertNativeISEUnixUnavailable(t, proxy)
	select {
	case <-redirected:
		t.Fatal("redirect reached the other endpoint")
	default:
	}
}

func TestNativeISEUnixSelection(t *testing.T) {
	t.Setenv("PANOLAB_ISE_NATIVE_TRANSPORT", "unix")
	proxy, err := loadNativeISEProxy()
	if err != nil || proxy == nil || proxy.url != "http://localhost/mcp" || proxy.token != "" {
		t.Fatal("Unix mode did not select a tokenless local client")
	}
	t.Setenv("PANOLAB_ISE_NATIVE_TRANSPORT", "typo")
	if _, err := loadNativeISEProxy(); err == nil {
		t.Fatal("accepted unknown transport")
	}
}

func assertNativeISEUnixUnavailable(t *testing.T, proxy *nativeISEProxy) {
	t.Helper()
	if got, err := proxy.call(t.Context(), "toolchain_info", Out{}); err == nil || err.Error() != "NATIVE_ISE_UNAVAILABLE" || got != nil {
		t.Fatalf("expected unavailable, got %v, %v", got, err)
	}
}

func nativeISEUnixFixture(t *testing.T, handler http.Handler) (*nativeISEProxy, string) {
	t.Helper()
	dir, err := os.MkdirTemp("", "ise-client-")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { os.RemoveAll(dir) })
	path := filepath.Join(dir, "ise.sock")
	listener, err := net.Listen("unix", path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	if err := os.Chmod(path, 0600); err != nil {
		t.Fatal(err)
	}
	server := &http.Server{Handler: handler}
	done := make(chan error, 1)
	go func() { done <- server.Serve(listener) }()
	t.Cleanup(func() {
		server.Close()
		if err := <-done; !errors.Is(err, http.ErrServerClosed) {
			t.Error(err)
		}
	})
	return newNativeISEUnixProxy(path), path
}
