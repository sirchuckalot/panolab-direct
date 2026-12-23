package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"os"
	osexec "os/exec"
	"os/signal"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

const devSocket = "/run/panolab-dev-mcp/dev.sock"
const devBitLimit = 8 << 20
const nativePythonDir = "/usr/local/bin"
const managedStdoutLimit = 64 << 10

// The SDK returns both structured content and a JSON text copy. Even with
// escaping the second copy, this budget leaves room in the Manager's 768 KiB cap.
const managedResultLimit = 128 << 10

var launcherID = regexp.MustCompile("^[a-f0-9]{32}$")
var decimalBytes = regexp.MustCompile("^[0-9]+$")

func managedRead(argv []string) bool {
	if (len(argv) != 5 && len(argv) != 7) ||
		argv[0] != "python3" || argv[1] != "-B" || argv[2] != "/repo/agent/launcher.py" ||
		!launcherID.MatchString(argv[4]) {
		return false
	}
	switch argv[3] {
	case "status", "result":
		return len(argv) == 5
	case "tail":
		return len(argv) == 5 || (argv[5] == "--bytes" && decimalBytes.MatchString(argv[6]))
	case "wait":
		if len(argv) == 5 {
			return true // launcher defaults to 170 seconds
		}
		seconds, err := strconv.Atoi(argv[6])
		return argv[5] == "--timeout" && decimalBytes.MatchString(argv[6]) && err == nil && seconds <= 170
	}
	return false
}

func validDevExec(in Exec) bool {
	if in.User != "dev" && in.User != "root" || len(in.Argv) < 1 || len(in.Argv) > 20 ||
		strings.HasPrefix(in.Argv[0], "@") {
		return false
	}
	for _, arg := range in.Argv {
		if len(arg) == 0 || len(arg) > 4096 || strings.ContainsRune(arg, 0) {
			return false
		}
	}
	return true
}

// The development server runs in the development PID namespace. As in the
// legacy admission check, a detached launcher supervisor or other live
// engineering process keeps the namespace busy.
func developmentIdle() (bool, error) {
	entries, err := os.ReadDir("/proc")
	if err != nil {
		return false, err
	}
	for _, entry := range entries {
		pid, err := strconv.Atoi(entry.Name())
		if err != nil || pid == 1 || pid == os.Getpid() {
			continue
		}
		data, err := os.ReadFile("/proc/" + entry.Name() + "/stat")
		if errors.Is(err, os.ErrNotExist) || errors.Is(err, syscall.ESRCH) {
			continue
		}
		end := bytes.LastIndexByte(data, ')')
		if err != nil || end < 0 || end+2 >= len(data) {
			return false, errors.New("development process state unavailable")
		}
		if data[end+2] != 'Z' {
			return false, nil
		}
	}
	return true, nil
}

type outputTail struct {
	data []byte
	max  int
}

func (tail *outputTail) Write(p []byte) (int, error) {
	n := len(p)
	if n >= tail.max {
		tail.data = append(tail.data[:0], p[n-tail.max:]...)
		return n, nil
	}
	if drop := len(tail.data) + n - tail.max; drop > 0 {
		copy(tail.data, tail.data[drop:])
		tail.data = tail.data[:len(tail.data)-drop]
	}
	tail.data = append(tail.data, p...)
	return n, nil
}

type bitstreamInput struct {
	JobID  string `json:"job_id"`
	SHA256 string `json:"sha256"`
	Bytes  int    `json:"bytes"`
	Data   string `json:"data"`
}

type managedOutput struct {
	buffer   bytes.Buffer
	overflow bool
}

func (out *managedOutput) Write(p []byte) (int, error) {
	if len(p) > managedStdoutLimit-out.buffer.Len() {
		out.overflow = true
	}
	if !out.overflow {
		out.buffer.Write(p)
	}
	return len(p), nil
}

func (out *managedOutput) result(code int, stderr string) Out {
	if out.overflow {
		return nativeFailure("MANAGED_OUTPUT_TOO_LARGE")
	}
	body := bytes.TrimSpace(out.buffer.Bytes())
	if len(body) == 0 && code == 0 || len(body) != 0 && (body[0] != '{' || !json.Valid(body)) {
		return nativeFailure("INVALID_MANAGED_OUTPUT")
	}
	result := Out{"ok": code == 0, "exit_code": code, "stdout": out.buffer.String(), "stderr": stderr}
	payload, err := json.Marshal(result)
	if err != nil || len(payload) > managedResultLimit {
		return nativeFailure("MANAGED_OUTPUT_TOO_LARGE")
	}
	return result
}

func runDevelopment(ctx context.Context, argv []string, input io.Reader) Out {
	cmd := osexec.CommandContext(ctx, argv[0], argv[1:]...)
	cmd.Dir = "/repo"
	cmd.Stdin = input
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	cmd.Cancel = func() error {
		err := syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL)
		if errors.Is(err, syscall.ESRCH) {
			return os.ErrProcessDone
		}
		return err
	}
	cmd.WaitDelay = 2 * time.Second
	stdout, stderr := outputTail{max: 24000}, outputTail{max: 12000}
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	var structured managedOutput
	managed := managedRead(argv)
	if managed {
		cmd.Stdout = &structured
	}
	err := cmd.Run()
	if ctx.Err() != nil {
		return nativeFailure("timeout")
	}
	var exit *osexec.ExitError
	code := 0
	if errors.As(err, &exit) {
		code = exit.ExitCode()
	} else if err != nil {
		return nativeFailure("DEVELOPMENT_COMMAND_FAILED")
	}
	if managed {
		return structured.result(code, string(stderr.data))
	}
	return Out{"ok": code == 0, "exit_code": code, "stdout": string(stdout.data), "stderr": string(stderr.data)}
}

func developmentServer(idle func() (bool, error), run func(context.Context, []string, io.Reader) Out, artifactFileLimit int64) http.Handler {
	s := mcp.NewServer(&mcp.Implementation{Name: "panolab-development", Version: "1.0.0"}, nil)
	// A buffered channel provides an immediate, bounded busy response.
	lane := make(chan struct{}, 1)
	withIdle := func(f func() Out) Out {
		select {
		case lane <- struct{}{}:
			defer func() { <-lane }()
		default:
			return nativeFailure("ENGINEERING_BUSY")
		}
		ready, err := idle()
		if err != nil {
			return nativeFailure("ENGINEERING_STATE_UNAVAILABLE")
		}
		if !ready {
			return nativeFailure("ENGINEERING_BUSY")
		}
		return f()
	}
	mcp.AddTool(s, &mcp.Tool{Name: "dev_status"}, func(context.Context, *mcp.CallToolRequest, Empty) (*mcp.CallToolResult, Out, error) {
		return nil, withIdle(func() Out { return Out{"ok": true} }), nil
	})
	mcp.AddTool(s, &mcp.Tool{Name: "dev_exec"}, func(ctx context.Context, _ *mcp.CallToolRequest, in Exec) (*mcp.CallToolResult, Out, error) {
		if !validDevExec(in) {
			return nil, nativeFailure("INVALID_DEVELOPMENT_COMMAND"), nil
		}
		ctx, cancel := context.WithTimeout(ctx, 180*time.Second)
		defer cancel()
		if managedRead(in.Argv) {
			return nil, run(ctx, in.Argv, nil), nil
		}
		return nil, withIdle(func() Out { return run(ctx, in.Argv, nil) }), nil
	})
	mcp.AddTool(s, &mcp.Tool{Name: "dev_receive_bitstream"}, func(ctx context.Context, _ *mcp.CallToolRequest, in bitstreamInput) (*mcp.CallToolResult, Out, error) {
		if !nativeISEID.MatchString(in.JobID) || !nativeISEDigest.MatchString(in.SHA256) ||
			in.Bytes <= 0 || in.Bytes > devBitLimit || len(in.Data) != base64.StdEncoding.EncodedLen(in.Bytes) {
			return nil, nativeFailure("ISE_EXPORT_DESTINATION_REJECTED"), nil
		}
		ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
		defer cancel()
		return nil, withIdle(func() Out {
			data, err := base64.StdEncoding.Strict().DecodeString(in.Data)
			if err != nil || len(data) != in.Bytes {
				return nativeFailure("ISE_EXPORT_DESTINATION_REJECTED")
			}
			const receiver = "import sys; sys.path.insert(0, '/usr/local/bin'); from ise_proxy import BITSTREAM_RECEIVER; exec(BITSTREAM_RECEIVER)"
			result := run(ctx, []string{"/usr/bin/python3", "-I", "-B", "-c", receiver,
				in.JobID, in.SHA256, strconv.Itoa(in.Bytes)}, bytes.NewReader(data))
			status, _ := result["stdout"].(string)
			status = strings.TrimSpace(status)
			if result["ok"] != true || (status != "EXPORTED" && status != "ALREADY_PRESENT") {
				return nativeFailure("ISE_EXPORT_DESTINATION_REJECTED")
			}
			return Out{"ok": true, "already_present": status == "ALREADY_PRESENT"}
		}), nil
	})
	mcp.AddTool(s, &mcp.Tool{Name: "dev_receive_artifact"}, func(ctx context.Context, _ *mcp.CallToolRequest, in attachmentReceive) (*mcp.CallToolResult, Out, error) {
		ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
		defer cancel()
		return nil, withIdle(func() Out { return receiveAttachment(ctx, run, in) }), nil
	})
	handler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return s },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true,
			MaxRequestBodyBytes: int64(base64.StdEncoding.EncodedLen(devBitLimit) + 8192)})
	mux := http.NewServeMux()
	mux.Handle("/mcp", handler)
	mux.HandleFunc(artifactStreamPath, func(w http.ResponseWriter, r *http.Request) {
		result := withIdle(func() Out { return receiveArtifactStream(r, run, artifactFileLimit) })
		// On early rejection, drain only bounded requests so Access can
		// finish sending and reliably receive the diagnostic response.
		if result["ok"] != true && r.ContentLength >= 0 && r.ContentLength <= attachmentSpoolLimit {
			_, _ = io.Copy(io.Discard, r.Body)
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(result)
	})
	return mux
}

func serveDevelopment(path string) error {
	artifactFileLimit, err := attachmentFileLimit(os.LookupEnv)
	if err != nil {
		return err
	}
	if _, err := configuredBytes(os.LookupEnv, "PANOLAB_ARTIFACT_STORE_BYTES", 256<<20, artifactFileLimit, 1<<30); err != nil {
		return err
	}
	if os.Geteuid() != 0 {
		return errors.New("native development requires the existing owner-mapped UID 0")
	}
	dir, err := os.OpenFile(filepath.Dir(path), os.O_RDONLY|syscall.O_DIRECTORY|syscall.O_NOFOLLOW, 0)
	if err != nil {
		return err
	}
	defer dir.Close()
	info, err := dir.Stat()
	if err != nil || info.Mode() != os.ModeDir|0700 || info.Sys().(*syscall.Stat_t).Uid != uint32(os.Geteuid()) {
		return errors.New("unsafe development socket directory")
	}
	if err := syscall.Flock(int(dir.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		return err
	}
	if err := removeStaleManagerSocket(path, uint32(os.Geteuid())); err != nil {
		return err
	}
	listener, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		return err
	}
	defer listener.Close()
	if err := os.Chmod(path, 0600); err != nil {
		return err
	}
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()
	server := &http.Server{Handler: developmentServer(developmentIdle, runDevelopment, artifactFileLimit),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 30 * time.Second, WriteTimeout: 190 * time.Second}
	go func() {
		<-ctx.Done()
		_ = server.Close()
	}()
	err = server.Serve(listener)
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}
