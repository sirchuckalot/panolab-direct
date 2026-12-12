package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"syscall"
)

const nativeISESocket = "/run/panolab-ise-mcp/ise.sock"

func newNativeISEUnixProxy(socket string) *nativeISEProxy {
	proxy := newNativeISEProxy("")
	proxy.url = "http://localhost/mcp"
	proxy.client.Transport = &http.Transport{
		DisableCompression: true,
		DisableKeepAlives:  true,
		DialContext:        nativeSocketDial(socket),
	}
	return proxy
}

func nativeSocketDial(socket string) func(context.Context, string, string) (net.Conn, error) {
	return func(ctx context.Context, _, _ string) (net.Conn, error) {
		uid := uint32(os.Geteuid())
		dir, err := os.Lstat(filepath.Dir(socket))
		if err != nil || dir.Mode() != os.ModeDir|0700 || dir.Sys().(*syscall.Stat_t).Uid != uid {
			return nil, errors.New("unsafe native MCP socket directory")
		}
		info, err := os.Lstat(socket)
		if err != nil || info.Mode() != os.ModeSocket|0600 || info.Sys().(*syscall.Stat_t).Uid != uid {
			return nil, errors.New("native MCP socket unavailable or unsafe")
		}
		return (&net.Dialer{}).DialContext(ctx, "unix", socket)
	}
}
