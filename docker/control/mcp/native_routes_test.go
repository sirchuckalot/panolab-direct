package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"io"
	"net/http"
	"os"
	"reflect"
	"strings"
	"sync/atomic"
	"testing"
)

func TestNativeRoutes(t *testing.T) {
	oldDev, oldISE := directDev, directISE
	t.Cleanup(func() { directDev, directISE = oldDev, oldISE })
	var devBusy, vendorBusy, vendorReportsState atomic.Bool
	vendorReportsState.Store(true)
	var callCount atomic.Int32
	var lastArgv atomic.Value
	_, path := nativeISEUnixFixture(t, developmentServer(func() (bool, error) {
		return !devBusy.Load(), nil
	}, func(_ context.Context, argv []string, _ io.Reader) Out {
		callCount.Add(1)
		lastArgv.Store(argv)
		return Out{"ok": true, "exit_code": 0, "stdout": "fixture", "stderr": ""}
	}, defaultAttachmentPolicy().fileLimit))
	directDev = nativeDevelopmentClient(path)
	directISE, _ = nativeISEUnixFixture(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var request struct {
			Params struct{ Name string }
		}
		if json.NewDecoder(r.Body).Decode(&request) != nil || request.Params.Name != "toolchain_info" {
			t.Error("unexpected worker call")
			http.Error(w, "", 400)
			return
		}
		fields := Out{"vendor": "Xilinx", "toolchain_version": "ISE 14.7"}
		if vendorReportsState.Load() {
			fields["engineering_busy"] = vendorBusy.Load()
		}
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(Out{"jsonrpc": "2.0", "id": 1,
			"result": Out{"structuredContent": fields, "content": []any{}}})
	}))
	call := func(argv ...string) Out {
		t.Helper()
		_, result, err := exec(t.Context(), nil, Exec{Argv: argv, User: "dev"})
		if err != nil {
			t.Fatal(err)
		}
		return result
	}
	_, availability, err := logs(t.Context(), nil, Name{Container: "panolab-direct-mcp-access"})
	if err != nil || availability["stdout"] != "panolab-direct-mcp-access available\n" {
		t.Fatalf("native access availability: %v, %v", availability, err)
	}
	argv := []string{"printf", "%s", "a; b"}
	if result := call(argv...); result["stdout"] != "fixture" || !reflect.DeepEqual(lastArgv.Load(), argv) {
		t.Fatalf("argv compatibility: %v, %v", result, lastArgv.Load())
	}
	devBusy.Store(true)
	if result := call(argv...); result["error"] != "ENGINEERING_BUSY" {
		t.Fatalf("development busy: %v", result)
	}
	_, result, _ := iseCall("build_start", Out{"Profile": "ise14-implementation", "Project": "fixture"})
	if result["error"] != "ENGINEERING_BUSY" {
		t.Fatalf("vendor start while development is busy: %v", result)
	}
	if result := call("@ise14", "build_start", "fixture"); result["error"] != "ENGINEERING_BUSY" {
		t.Fatalf("compatibility start while development is busy: %v", result)
	}
	if result := call("@ise-e2e", "start", "fixture"); result["error"] != "OWNER_LOCAL_INFRASTRUCTURE_REQUIRED" {
		t.Fatalf("historical acceptance start: %v", result)
	}
	devBusy.Store(false)
	vendorBusy.Store(true)
	if result := call(argv...); result["error"] != "ENGINEERING_BUSY" {
		t.Fatalf("vendor busy: %v", result)
	}
	_, result, _ = repoService(Out{"action": "write"})
	if result["error"] != "ENGINEERING_BUSY" {
		t.Fatalf("Git mutation admitted while vendor is busy: %v", result)
	}
	devBusy.Store(true)
	engineering.Lock()
	func() {
		defer engineering.Unlock()
		for _, op := range []string{"status", "result", "tail", "wait"} {
			probe := []string{"python3", "-B", "/repo/agent/launcher.py", op, strings.Repeat("a", 32)}
			if result := call(probe...); result["ok"] != true || !reflect.DeepEqual(lastArgv.Load(), probe) {
				t.Fatalf("managed %s compatibility: %v", op, result)
			}
		}
		wait := []string{"python3", "-B", "/repo/agent/launcher.py", "wait", strings.Repeat("b", 32)}
		for _, seconds := range []string{"0", "170"} {
			if result := call(append(wait, "--timeout", seconds)...); result["ok"] != true {
				t.Fatalf("bounded wait: %v", result)
			}
		}
		for _, bad := range [][]string{argv, append(wait, "--timeout", "171"), append(wait, "--timeout", "-1"),
			append(wait, "--timeout", "NaN"), append(wait, "--timeout", "99999999999999999999"),
			append(wait, "--bytes", "1"), append(wait, "--timeout"), append(wait, "--timeout", "1", "extra"),
			append(wait[:4:4], "bad"), append(wait[:3:3], "start", wait[4]), append(wait[:3:3], "status", wait[4], "--timeout", "1")} {
			if result := call(bad...); result["error"] != "ENGINEERING_BUSY" {
				t.Fatalf("admitted %q: %v", bad, result)
			}
		}
	}()
	devBusy.Store(false)
	for _, action := range []string{"build", "pull", "create", "attach_checkout", "lifecycle"} {
		if result := nativeRoute(Out{"action": action}); result["error"] != "OWNER_LOCAL_INFRASTRUCTURE_REQUIRED" {
			t.Fatalf("administrative action %s: %v", action, result)
		}
	}
	if result := call("@maintenance", "printf"); result["error"] != "OWNER_LOCAL_INFRASTRUCTURE_REQUIRED" {
		t.Fatalf("maintenance alias: %v", result)
	}
	vendorReportsState.Store(false)
	if result := call(argv...); result["error"] != "ENGINEERING_STATE_UNAVAILABLE" {
		t.Fatalf("old worker failed open: %v", result)
	}
	vendorReportsState.Store(true)
	vendorBusy.Store(false)
	if err := os.Chmod(path, 0666); err != nil {
		t.Fatal(err)
	}
	if result := call(argv...); result["error"] != "NATIVE_DEVELOPMENT_UNAVAILABLE" || callCount.Load() != 7 {
		t.Fatalf("unsafe socket or fallback: %v (%d executions)", result, callCount.Load())
	}
}

func TestNativeDevelopmentBoundedReceiver(t *testing.T) {
	const job = "1795652101955866441"
	var calls atomic.Int32
	_, path := nativeISEUnixFixture(t, developmentServer(func() (bool, error) { return true, nil },
		func(_ context.Context, argv []string, input io.Reader) Out {
			calls.Add(1)
			data, err := io.ReadAll(input)
			if err != nil || len(data) != devBitLimit || data[0] != 0 || argv[0] != "/usr/bin/python3" ||
				argv[5] != job {
				t.Errorf("invalid receiver invocation: %v, %d, %v", argv, len(data), err)
			}
			return Out{"ok": true, "stdout": "ALREADY_PRESENT\n"}
		}, defaultAttachmentPolicy().fileLimit))
	proxy := nativeDevelopmentClient(path)
	args := Out{"job_id": job, "sha256": strings.Repeat("0", 64), "bytes": devBitLimit,
		"data": base64.StdEncoding.EncodeToString(make([]byte, devBitLimit))}
	result, err := proxy.rawCall(t.Context(), "dev_receive_bitstream", args, 4096)
	if err != nil || result["already_present"] != true || calls.Load() != 1 {
		t.Fatalf("maximum bitstream: %v, %v", result, err)
	}
	args["bytes"] = devBitLimit + 1
	result, err = proxy.rawCall(t.Context(), "dev_receive_bitstream", args, 4096)
	if err != nil || result["error"] != "ISE_EXPORT_DESTINATION_REJECTED" || calls.Load() != 1 {
		t.Fatalf("oversized bitstream: %v, %v", result, err)
	}
	if _, err := proxy.rawCall(t.Context(), "lab_lifecycle", Out{}, 4096); err == nil {
		t.Fatal("development exposed an administrative tool")
	}
}

func TestDevelopmentExecOutputTail(t *testing.T) {
	got := runDevelopment(t.Context(), []string{"/usr/bin/python3", "-I", "-B", "-c",
		"import sys; print('x'*50000+'END'); sys.stderr.write('y'*30000+'ERR'); sys.exit(3)"}, nil)
	out, _ := got["stdout"].(string)
	stderr, _ := got["stderr"].(string)
	if got["exit_code"] != 3 || got["ok"] != false || len(out) != 24000 || len(stderr) != 12000 ||
		!strings.HasSuffix(out, "END\n") || !strings.HasSuffix(stderr, "ERR") {
		t.Fatalf("invalid bounded result: status=%v stdout=%d stderr=%d", got["exit_code"], len(out), len(stderr))
	}
}

func TestManagedStructuredOutput(t *testing.T) {
	for _, tc := range []struct {
		name, content, stderr, failure string
		code                           int
	}{
		{name: "status", content: `{"state":"running"}`},
		{name: "result", content: `{"state":"succeeded","final_message_file":"final-message.txt"}`},
		{name: "default tail escaping", content: `{"tail":"` + strings.Repeat(`\u0001`, 8192) + `"}`},
		{name: "larger tail", content: `{"tail":"` + strings.Repeat("x", 32768) + `"}`},
		{name: "escaped overflow", content: `{"tail":"` + strings.Repeat(`\u0001`, 12000) + `"}`, failure: "MANAGED_OUTPUT_TOO_LARGE"},
		{name: "wire overflow", content: `{"tail":"` + strings.Repeat(`\u0001`, 10000) + `"}`, stderr: strings.Repeat("\x01", 12000), failure: "MANAGED_OUTPUT_TOO_LARGE"},
		{name: "invalid JSON", content: `{"tail":`, failure: "INVALID_MANAGED_OUTPUT"},
		{name: "missing JSON", failure: "INVALID_MANAGED_OUTPUT"},
		{name: "nonzero launcher status", content: `{"state":"failed"}`, code: 2},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var output managedOutput
			mid := len(tc.content) / 2
			for _, part := range []string{tc.content[:mid], tc.content[mid:]} {
				_, _ = output.Write([]byte(part))
			}
			got := output.result(tc.code, tc.stderr)
			if tc.failure != "" {
				if got["ok"] != false || got["error"] != tc.failure || got["stdout"] != nil {
					t.Fatalf("wanted %s without stdout, got status=%v error=%v", tc.failure, got["ok"], got["error"])
				}
			} else if got["ok"] != (tc.code == 0) || got["exit_code"] != tc.code || got["stdout"] != tc.content {
				t.Fatalf("structured response changed: status=%v exit=%v", got["ok"], got["exit_code"])
			}
		})
	}
}
