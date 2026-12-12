package main

import (
	"crypto/subtle"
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

type managerIngress struct {
	socketOnly bool
	bearer     []byte
}

func managerIngressFromEnvironment(lookup func(string) (string, bool), readFile func(string) ([]byte, error)) (managerIngress, error) {
	mode, configured := lookup("PANOLAB_MANAGER_INGRESS")
	if configured && mode == "unix" {
		return managerIngress{socketOnly: true}, nil
	}
	if configured && mode != "legacy" {
		return managerIngress{}, errors.New("invalid PANOLAB_MANAGER_INGRESS: expected unix or legacy")
	}
	bearer, err := readFile("/run/secrets/mcp-bearer")
	if err != nil || len(bearer) < 39 {
		return managerIngress{}, errors.New("private MCP bearer missing")
	}
	return managerIngress{bearer: bearer}, nil
}

func (ingress managerIngress) handler(mcpHandler http.Handler) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/mcp", func(w http.ResponseWriter, r *http.Request) {
		if !ingress.socketOnly && subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")), ingress.bearer) != 1 {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		mcpHandler.ServeHTTP(w, r)
	})
	return mux
}

func (ingress managerIngress) listen(socketDirectory string) (net.Listener, error) {
	if !ingress.socketOnly {
		return net.Listen("tcp", ":8767")
	}
	// The host supplies a dedicated setgid directory. Only Manager may
	// create entries. The tunnel's group can traverse it and dial the socket.
	directory, err := os.OpenFile(socketDirectory, os.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_DIRECTORY, 0)
	if err != nil {
		return nil, fmt.Errorf("Manager socket directory: %w", err)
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
	if info.Mode() != os.ModeDir|os.ModeSetgid|0750 || info.Sys().(*syscall.Stat_t).Uid != uid {
		return nil, errors.New("Manager socket directory must be owned by Manager with mode 2750")
	}
	// Serialize Manager startups on the shared directory inode, including
	// across containers. The kernel releases this lock on process death.
	if err := syscall.Flock(int(directory.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		return nil, fmt.Errorf("lock Manager socket directory: %w", err)
	}
	path := filepath.Join(socketDirectory, "manager.sock")
	if err := removeStaleManagerSocket(path, uid); err != nil {
		return nil, err
	}
	listener, err := net.Listen("unix", path)
	if err != nil {
		return nil, fmt.Errorf("bind Manager socket: %w", err)
	}
	if err := os.Chmod(path, 0660); err != nil {
		listener.Close()
		return nil, fmt.Errorf("restrict Manager socket: %w", err)
	}
	keepDirectory = true
	return &managerSocketListener{Listener: listener, directory: directory}, nil
}

// The directory owner and host administrators are trusted. The tunnel group
// can connect but cannot change entries, and only one Manager holds the lock.
func removeStaleManagerSocket(path string, uid uint32) error {
	info, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil {
		return err
	}
	if info.Mode().Type() != os.ModeSocket || info.Sys().(*syscall.Stat_t).Uid != uid {
		return errors.New("refusing to replace a non-socket or foreign-owned Manager path")
	}
	conn, err := net.DialTimeout("unix", path, time.Second)
	if err == nil {
		conn.Close()
		return errors.New("Manager socket is already serving")
	}
	if !errors.Is(err, syscall.ECONNREFUSED) {
		return fmt.Errorf("cannot establish that Manager socket is stale: %w", err)
	}
	current, err := os.Lstat(path)
	if err != nil || !os.SameFile(info, current) || current.Sys().(*syscall.Stat_t).Uid != uid {
		return errors.New("Manager socket changed during recovery")
	}
	return os.Remove(path)
}

type managerSocketListener struct {
	net.Listener
	directory *os.File
	closeOnce sync.Once
	closeErr  error
}

func (listener *managerSocketListener) Close() error {
	listener.closeOnce.Do(func() {
		// UnixListener unlinks the name before releasing the directory lock.
		listener.closeErr = errors.Join(listener.Listener.Close(), listener.directory.Close())
	})
	return listener.closeErr
}
