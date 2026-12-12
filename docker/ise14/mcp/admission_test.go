package main

import (
	"path/filepath"
	"testing"
)

func TestWorkerNativeAdmission(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("XILINXD_LICENSE_FILE", filepath.Join(dir, "absent-license"))
	originalRoot := root
	root = dir
	const id = "1795652101955866441"
	t.Cleanup(func() {
		root = originalRoot
		jobs.Lock()
		delete(jobs.items, id)
		jobs.Unlock()
	})
	probe := func(want bool) {
		t.Helper()
		_, data, err := toolchain(t.Context(), nil, Empty{})
		if err != nil || data.EngineeringBusy == nil || *data.EngineeringBusy != want ||
			len(data.WorkerDiagnostics) != 8 || !data.WorkerDiagnostics["results_directory"] {
			t.Fatalf("unexpected admission data: %+v, %v", data, err)
		}
	}
	probe(false)
	jobs.Lock()
	jobs.items[id] = &job{id: id, state: "running"}
	jobs.Unlock()
	probe(true)
	jobs.Lock()
	jobs.items[id].state = "succeeded"
	jobs.Unlock()
	probe(false)
}
