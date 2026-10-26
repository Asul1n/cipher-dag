package main

import (
	"bytes"
	"encoding/json"
	"runtime"
	"strconv"
	"testing"
)

// items 模式有多组时，dl 包的回调只按组内 chunk（0..16）上报；
// progressGroup 必须把组内进度归一成整个阶段的单调进度，
// 不能用候选数当偏移（否则会倒退或超过 100%）。
func TestProgressGroupNormalizesChunks(t *testing.T) {
	var events [][2]int
	pg := newProgressGroup(3, func(done, total int) {
		events = append(events, [2]int{done, total})
	})
	for g := 0; g < 3; g++ {
		cb := pg.cb()
		for d := 1; d <= 16; d++ {
			cb(d, 16)
		}
		pg.next()
	}
	if len(events) != 48 {
		t.Fatalf("事件数=%d，期望 48", len(events))
	}
	for i, ev := range events {
		if ev[1] != 48 {
			t.Fatalf("第 %d 条 total=%d，期望恒为 48", i, ev[1])
		}
		if ev[0] != i+1 {
			t.Fatalf("第 %d 条 done=%d，期望 %d（单调、无倒退）", i, ev[0], i+1)
		}
	}
}

// 组内 chunk 总数由回调给出（不硬编码 16）：下一组的偏移按上一组的 chunk 数推进。
func TestProgressGroupUsesReportedChunkTotal(t *testing.T) {
	var events [][2]int
	pg := newProgressGroup(2, func(done, total int) {
		events = append(events, [2]int{done, total})
	})
	cb := pg.cb()
	for d := 1; d <= 8; d++ {
		cb(d, 8)
	}
	pg.next()
	cb = pg.cb()
	for d := 1; d <= 8; d++ {
		cb(d, 8)
	}
	if len(events) != 16 {
		t.Fatalf("事件数=%d，期望 16", len(events))
	}
	if events[len(events)-1] != [2]int{16, 16} {
		t.Fatalf("最后一条=%v，期望 {16 16}", events[len(events)-1])
	}
}

func TestEventWriterGroup(t *testing.T) {
	var buf bytes.Buffer
	w := &eventWriter{enc: json.NewEncoder(&buf)}
	w.group("count", 2, 5, "Δ_in 2800/0010", "4 个 δ（840a8000 …）")

	var evt map[string]any
	if err := json.NewDecoder(&buf).Decode(&evt); err != nil {
		t.Fatal(err)
	}
	if evt["type"] != "group" || evt["stage"] != "count" {
		t.Fatalf("type/stage=%v/%v", evt["type"], evt["stage"])
	}
	if evt["index"].(float64) != 2 || evt["total"].(float64) != 5 {
		t.Fatalf("index/total=%v/%v", evt["index"], evt["total"])
	}
	if evt["label"] != "Δ_in 2800/0010" || evt["detail"] != "4 个 δ（840a8000 …）" {
		t.Fatalf("label/detail=%v/%v", evt["label"], evt["detail"])
	}
}

func TestHexPreview(t *testing.T) {
	got := hexPreview([]uint32{0x840a8000, 0x81088102, 0x05420040, 0x860a8200}, 3)
	want := "（840a8000 81088102 05420040 …）"
	if got != want {
		t.Fatalf("hexPreview=%q want %q", got, want)
	}
}

func TestEnvJobs(t *testing.T) {
	for _, c := range []struct {
		v    string
		want int
		ok   bool
	}{
		{"4", 4, true},
		{"1", 1, true},
		{"", 0, false},
		{"abc", 0, false},
		{"0", 0, false},
		{"-2", 0, false},
	} {
		t.Setenv("CRYPT_ENGINE_JOBS", c.v)
		got, ok := envJobs()
		if ok != c.ok || got != c.want {
			t.Fatalf("CRYPT_ENGINE_JOBS=%q → (%d,%v)，期望 (%d,%v)", c.v, got, ok, c.want, c.ok)
		}
	}
}

func TestClampJobsEnvAndCap(t *testing.T) {
	t.Setenv("CRYPT_ENGINE_JOBS", "3")
	if got := clampJobs(0); got != 3 {
		t.Fatalf("clampJobs= %d，期望 3", got)
	}
	t.Setenv("CRYPT_ENGINE_JOBS", strconv.Itoa(runtime.NumCPU()+5))
	if got := clampJobs(0); got != runtime.NumCPU() {
		t.Fatalf("clampJobs=%d，期望上限 NumCPU=%d", got, runtime.NumCPU())
	}
	// 未设置时沿用旧默认 min(NumCPU,12)
	t.Setenv("CRYPT_ENGINE_JOBS", "")
	want := runtime.NumCPU()
	if want > 12 {
		want = 12
	}
	if got := clampJobs(0); got != want {
		t.Fatalf("clampJobs=%d，期望默认 %d", got, want)
	}
}
