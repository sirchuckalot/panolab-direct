package main

// New native timing operations are sent directly to the embedded ISE MCP
// server. Existing staging and legacy result projections retain their
// established owners. The Manager never receives a Docker socket.
import (
 "context"
 "github.com/modelcontextprotocol/go-sdk/mcp"
)

type ISEBuildRequest struct {
 Profile string
 Project string
}
type ISEJobRequest struct {
 ID string
}
type ISEResultRequest struct {
 ID string
 Artifact string `json:"Artifact,omitempty" jsonschema:"Optional design.twr summary, design.twr:paths:N, design.twr:identity, timing-evidence, bridge-metadata, bridge-file:NAME:OFFSET, or bridge-diagnostics:NAME"`
}
type ISEStageRequest struct {
 Project string
}
func iseCall(tool string, args Out)(*mcp.CallToolResult,Out,error){
 if nativeISEDispatch(tool,args,directISE!=nil){return callNativeISE(tool,args)}
 return broker(Out{"action":"ise_rpc","tool":tool,"arguments":args})
}
func registerISETools(s *mcp.Server, call func(string, Out) (*mcp.CallToolResult, Out, error)){
 mcp.AddTool(s,&mcp.Tool{Name:"ise_toolchain_info",Description:"Inspect the isolated ISE 14.7 build worker (no license disclosure)"},
  func(_ context.Context,_ *mcp.CallToolRequest,_ Empty)(*mcp.CallToolResult,Out,error){
   return call("toolchain_info",Out{})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_worker_diagnostics",Description:"Inspect safe worker project and results-directory readiness without secrets or logs"},
  func(_ context.Context,_ *mcp.CallToolRequest,_ Empty)(*mcp.CallToolResult,Out,error){
   return call("diagnose",Out{})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_project_stage",Description:"Stage a validated immutable FPGA source revision from the approved development workspace (no vendor rebuild or hardware programming)"},
  func(_ context.Context,_ *mcp.CallToolRequest,in ISEStageRequest)(*mcp.CallToolResult,Out,error){
   return broker(Out{"action":"ise_stage","project":in.Project})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_build_start",Description:"Start a bounded ISE Spartan-6 implementation or native timing profile; no FPGA programming"},
  func(_ context.Context,_ *mcp.CallToolRequest,in ISEBuildRequest)(*mcp.CallToolResult,Out,error){
   return call("build_start",Out{"Profile":in.Profile,"Project":in.Project})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_build_status",Description:"Check a bounded ISE build job by numeric ID"},
  func(_ context.Context,_ *mcp.CallToolRequest,in ISEJobRequest)(*mcp.CallToolResult,Out,error){
   return call("build_status",Out{"ID":in.ID})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_build_result",Description:"Read verified ISE metadata, timing evidence bounded approved bridge artifact pages or typed failed-bridge diagnostics"},
  func(_ context.Context,_ *mcp.CallToolRequest,in ISEResultRequest)(*mcp.CallToolResult,Out,error){
   return call("build_result",Out{"ID":in.ID,"Artifact":in.Artifact})
  })
 mcp.AddTool(s,&mcp.Tool{Name:"ise_build_cancel",Description:"Cancel a running ISE project build by numeric ID"},
  func(_ context.Context,_ *mcp.CallToolRequest,in ISEJobRequest)(*mcp.CallToolResult,Out,error){
   return call("build_cancel",Out{"ID":in.ID})
  })
}
