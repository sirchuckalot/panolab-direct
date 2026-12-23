package main

import (
	"bytes"
	"context"
	"encoding/json"
	osexec "os/exec"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

var directDev = nativeDevelopmentClient(devSocket)
var directSetup *setupProxy

func nativeFailure(category string) Out { return Out{"ok": false, "error": category} }

func nativeDevelopmentClient(path string) *nativeISEProxy {
	client := newNativeISEUnixProxy(path)
	client.client.Timeout = 185 * time.Second
	return client
}

func developmentState(ctx context.Context) Out {
	data, err := directDev.rawCall(ctx, "dev_status", Out{}, 4096)
	if err != nil {
		return nativeFailure("ENGINEERING_STATE_UNAVAILABLE")
	}
	switch {
	case data["ok"] == true:
		return Out{"ok": true}
	case data["error"] == "ENGINEERING_BUSY":
		return nativeFailure("ENGINEERING_BUSY")
	default:
		return nativeFailure("ENGINEERING_STATE_UNAVAILABLE")
	}
}

func vendorState(ctx context.Context) Out {
	if directISE != nil {
		data, err := directISE.rawCall(ctx, "toolchain_info", Out{}, nativeISEResponseLimit)
		if err == nil && data["vendor"] == "Xilinx" && data["toolchain_version"] == "ISE 14.7" {
			switch data["engineering_busy"] {
			case true:
				return nativeFailure("ENGINEERING_BUSY")
			case false:
				return Out{"ok": true}
			}
		}
	}
	return nativeFailure("ENGINEERING_STATE_UNAVAILABLE")
}

func engineeringAdmission() (*mcp.CallToolResult, Out, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	return nil, engineeringState(ctx), nil
}

func engineeringState(ctx context.Context) Out {
	if state := developmentState(ctx); state["ok"] != true {
		return state
	}
	return vendorState(ctx)
}

func nativeRoute(request Out) Out {
	switch request["action"] {
	case "status":
		return nativeAvailability("")
	case "logs":
		name, _ := request["container"].(string)
		if name == "" {
			return nativeFailure("UNKNOWN_NATIVE_SERVICE")
		}
		return nativeAvailability(name)
	case "exec":
		argv, _ := request["argv"].([]string)
		user, _ := request["user"].(string)
		return nativeExec(Exec{Argv: argv, User: user})
	case "ise_stage", "ise_rpc":
		return nativeISEProjection(request)
	default:
		return nativeFailure("OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
	}
}

func nativeAvailability(name string) Out {
	const dev = "panolab-direct-dev-1"
	const ise = "panolab-direct-ise14-worker-1"
	const manager = "panolab-direct-mcp-access"
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	line := func(name string, probe func(context.Context) Out) string {
		state := probe(ctx)
		switch {
		case state["ok"] == true:
			return name + " available\n"
		case state["error"] == "ENGINEERING_BUSY":
			return name + " busy\n"
		default:
			return name + " unavailable\n"
		}
	}
	var stdout string
	switch name {
	case "":
		stdout = manager + " available\n" + line(dev, developmentState) + line(ise, vendorState)
	case dev:
		stdout = line(dev, developmentState)
	case ise:
		stdout = line(ise, vendorState)
	case manager, "panolab-manager":
		stdout = manager + " available\n"
	case "panolab-direct-connect-setup-1", "panolab-direct-connect-tunnel-1":
		stdout = name + " availability unavailable via native engineering services\n"
	default:
		return nativeFailure("UNKNOWN_NATIVE_SERVICE")
	}
	return Out{"ok": true, "exit_code": 0, "stdout": stdout, "stderr": ""}
}

func nativeExec(in Exec) Out {
	if len(in.Argv) == 0 {
		return nativeFailure("INVALID_DEVELOPMENT_COMMAND")
	}
	switch in.Argv[0] {
	case "@ise14":
		return nativeISECompatibility(in.Argv)
	case "@setup":
		return nativeSetupCompatibility(in.Argv)
	case "@ise-e2e":
		if len(in.Argv) != 3 || (in.Argv[1] != "status" && in.Argv[1] != "result") {
			return nativeFailure("OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
		}
		return runISEProjection(Out{"action": "ise_e2e_read", "operation": in.Argv[1], "id": in.Argv[2]})
	case "@maintenance":
		return nativeFailure("OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
	}
	if !validDevExec(in) {
		return nativeFailure("INVALID_DEVELOPMENT_COMMAND")
	}
	if !managedRead(in.Argv) {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		if state := vendorState(ctx); state["ok"] != true {
			return state
		}
	}
	data, err := directDev.rawCall(context.Background(), "dev_exec", Out{"Argv": in.Argv, "User": in.User}, 768<<10)
	if err != nil {
		return nativeFailure("NATIVE_DEVELOPMENT_UNAVAILABLE")
	}
	return data
}

func nativeISECompatibility(argv []string) Out {
	if len(argv) < 2 || len(argv) > 4 {
		return nativeFailure("INVALID_ISE_COMPATIBILITY_CALL")
	}
	tool, args := argv[1], Out{}
	switch tool {
	case "stage":
		if len(argv) == 3 {
			return nativeISEProjection(Out{"action": "ise_stage", "project": argv[2]})
		}
	case "build_start":
		if len(argv) == 3 {
			args = Out{"Profile": "ise14-implementation", "Project": argv[2]}
		}
	case "build_status", "build_cancel", "build_result":
		if len(argv) == 3 || (tool == "build_result" && len(argv) == 4) {
			args["ID"] = argv[2]
			if len(argv) == 4 {
				args["Artifact"] = argv[3]
			}
		}
	case "toolchain_info", "diagnose":
		if len(argv) == 2 {
			return nativeISEProjection(Out{"action": "ise_rpc", "tool": tool, "arguments": args})
		}
	}
	if len(args) == 0 {
		return nativeFailure("INVALID_ISE_COMPATIBILITY_CALL")
	}
	return nativeISEProjection(Out{"action": "ise_rpc", "tool": tool, "arguments": args})
}

func nativeISEProjection(request Out) Out {
	tool, _ := request["tool"].(string)
	args, _ := request["arguments"].(Out)
	if request["action"] == "ise_stage" || tool == "build_start" ||
		(tool == "build_result" && args["Artifact"] == "design.bit:export") {
		_, ready, _ := engineeringAdmission()
		if ready["ok"] != true {
			return ready
		}
	}
	if request["action"] == "ise_stage" {
		return runISEProjection(request)
	}
	if directISE == nil {
		return nativeFailure("NATIVE_ISE_NOT_CONFIGURED")
	}
	request["transport"] = "unix"
	if directISE.token != "" {
		request["transport"] = "http"
	}
	request["token"] = directISE.token
	return runISEProjection(request)
}

func runISEProjection(request Out) Out {
	ctx, cancel := context.WithTimeout(context.Background(), 115*time.Second)
	defer cancel()
	payload, err := json.Marshal(request)
	if err != nil || len(payload) > 65536 {
		return nativeFailure("ISE_NATIVE_REQUEST_INVALID")
	}
	cmd := osexec.CommandContext(ctx, "/usr/bin/python3", "-I", "-B", nativePythonDir+"/ise_direct.py")
	cmd.Stdin = bytes.NewReader(payload)
	output := outputTail{max: 65537}
	cmd.Stdout = &output
	if err := cmd.Run(); err != nil || len(output.data) > 65536 {
		return nativeFailure("ISE_NATIVE_PROJECTION_UNAVAILABLE")
	}
	var result Out
	if json.Unmarshal(output.data, &result) != nil || result == nil ||
		(directISE != nil && directISE.token != "" && bytes.Contains(output.data, []byte(directISE.token))) {
		return nativeFailure("ISE_NATIVE_RESPONSE_INVALID")
	}
	return result
}

func nativeSetupCompatibility(argv []string) Out {
	if len(argv) != 2 {
		return nativeFailure("SETUP_OPERATION_NOT_ALLOWED")
	}
	operation := argv[1]
	tools := map[string]string{"info": "lab_status", "inspect": "ise_media_inspect", "status": "ise_install_status"}
	tool, ok := tools[operation]
	if operation == "reject_invalid_install" {
		return nativeFailure("OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
	}
	if !ok {
		return nativeFailure("SETUP_OPERATION_NOT_ALLOWED")
	}
	if directSetup == nil {
		return Out{"ok": true, "operation": operation, "available": false, "state": "unavailable"}
	}
	_, value, err := directSetup.call(context.Background(), tool, Empty{})
	if err != nil {
		return Out{"ok": true, "operation": operation, "available": false, "state": "unavailable"}
	}
	fields, ok := value.(map[string]any)
	if !ok {
		return nativeFailure("SETUP_FIELDS_INVALID")
	}
	result := Out{"ok": true, "operation": operation, "available": true}
	switch operation {
	case "info":
		for _, field := range []string{"tarball", "license", "installed", "docker_socket"} {
			result[field] = fields[field] == true
		}
	case "inspect":
		digest, ok := fields["sha256"].(string)
		size, sizeOK := fields["bytes"].(float64)
		if !ok || !installSHA256.MatchString(digest) || !sizeOK || size <= 0 || size >= 1<<53 || size != float64(int64(size)) {
			return nativeFailure("SETUP_MEDIA_RESULT_INVALID")
		}
		result["archive_sha256"], result["archive_bytes"], result["license"] = digest, size, fields["license"] == true
	case "status":
		switch fields["state"] {
		case "not_started", "running", "interrupted", "failed", "succeeded", "corrupt":
			result["install_state"], result["error_present"] = fields["state"], fields["error"] != nil && fields["error"] != ""
		default:
			return nativeFailure("SETUP_STATE_INVALID")
		}
	}
	return result
}
