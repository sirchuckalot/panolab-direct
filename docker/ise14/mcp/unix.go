package main

import (
	"errors"
	"fmt"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"sync"
	"syscall"
	"time"
)

const iseSocketDirectory = "/run/panolab-ise-mcp"

func iseUnixHandler(mcpHandler http.Handler) http.Handler {
	mux := http.NewServeMux()
	mux.Handle("/mcp", mcpHandler)
	return mux
}

func listenISEUnix(directoryPath string) (net.Listener, error) {
	directory, err := os.OpenFile(directoryPath, os.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_DIRECTORY, 0)
	if err != nil {
		return nil, fmt.Errorf("ISE socket directory: %w", err)
	}
	keepDirectory := false
	defer func() {
		if !keepDirectory {
			directory.Close()
		}
	}()
	info, err := directory.Stat()
	if err != nil {
		return nil, err
	}
	uid := uint32(os.Geteuid())
	if info.Mode() != os.ModeDir|0700 || info.Sys().(*syscall.Stat_t).Uid != uid {
		return nil, errors.New("ISE socket directory must be owned by the worker with mode 0700")
	}
	// As with Manager ingress, keep the directory locked through listener close.
	if err := syscall.Flock(int(directory.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		return nil, fmt.Errorf("lock ISE socket directory: %w", err)
	}
	path := filepath.Join(directoryPath, "ise.sock")
	if err := removeStaleISESocket(path, uid); err != nil {
		return nil, err
	}
	listener, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		return nil, err
	}
	if err := os.Chmod(path, 0600); err != nil {
		listener.Close()
		return nil, err
	}
	keepDirectory = true
	return &iseUnixListener{UnixListener: listener, directory: directory}, nil
}

func removeStaleISESocket(path string, uid uint32) error {
	info, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil {
		return err
	}
	if info.Mode().Type() != os.ModeSocket || info.Sys().(*syscall.Stat_t).Uid != uid {
		return errors.New("refusing to replace a non-socket or foreign-owned ISE path")
	}
	conn, err := net.DialTimeout("unix", path, time.Second)
	if err == nil {
		conn.Close()
		return errors.New("ISE socket is already serving")
	}
	if !errors.Is(err, syscall.ECONNREFUSED) {
		return fmt.Errorf("cannot establish that ISE socket is stale: %w", err)
	}
	current, err := os.Lstat(path)
	if err != nil || !os.SameFile(info, current) || current.Sys().(*syscall.Stat_t).Uid != uid {
		return errors.New("ISE socket changed during recovery")
	}
	return os.Remove(path)
}

type iseUnixListener struct {
	*net.UnixListener
	directory *os.File
	closeOnce sync.Once
	closeErr  error
}

func (listener *iseUnixListener) Close() error {
	listener.closeOnce.Do(func() {
		listener.closeErr = errors.Join(listener.UnixListener.Close(), listener.directory.Close())
	})
	return listener.closeErr
}
