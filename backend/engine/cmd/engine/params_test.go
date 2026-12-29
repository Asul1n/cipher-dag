package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestParseHex16(t *testing.T) {
	for _, c := range []struct {
		in string
		ok bool
		v  uint16
	}{
		{"0211", true, 0x0211}, {"ffff", true, 0xffff},
		{"", false, 0}, {"12345", false, 0}, {"xyz", false, 0},
	} {
		v, err := parseHex16(c.in)
		if c.ok && err != nil {
			t.Fatalf("parseHex16(%q) 意外失败: %v", c.in, err)
		}
		if !c.ok && err == nil {
			t.Fatalf("parseHex16(%q) 应失败", c.in)
		}
		if c.ok && v != c.v {
			t.Fatalf("parseHex16(%q)=%04x want %04x", c.in, v, c.v)
		}
	}
}

func TestParseHex32List(t *testing.T) {
	in := `["00020000","60207020"]`
	var ss []string
	if err := json.NewDecoder(strings.NewReader(in)).Decode(&ss); err != nil {
		t.Fatal(err)
	}
	vs, err := parseHex32List(ss)
	if err != nil {
		t.Fatal(err)
	}
	if len(vs) != 2 || vs[0] != 0x00020000 || vs[1] != 0x60207020 {
		t.Fatalf("vs=%08x", vs)
	}
	if _, err := parseHex32List([]string{"123456789"}); err == nil {
		t.Fatal("9 位 hex（超 uint32）应失败")
	}
	if _, err := parseHex32List([]string{"xyz"}); err == nil {
		t.Fatal("非 hex 字符应失败")
	}
}

// 三切组合生成：len(deltas)×len(mus) 且 (δ,μ) 顺序确定（δ 外层 μ 内层）。
func TestThreeCutCombos(t *testing.T) {
	combos := threeCutCombos([]uint32{1, 2}, []uint32{10, 20, 30})
	if len(combos) != 6 {
		t.Fatalf("len=%d", len(combos))
	}
	// δ 外层：前 3 个 di=0，后 3 个 di=1；μ 内层递增
	if combos[0].di != 0 || combos[0].mi != 0 || combos[2].mi != 2 || combos[3].di != 1 || combos[3].mi != 0 {
		t.Fatalf("combos=%+v", combos)
	}
}

// 真值 C 对数上限：0/负数 = 全部；正数截前 N；超过总数不补。
func TestLimitTotalPairs(t *testing.T) {
	all := []int{1, 2, 3, 4, 5}
	for _, c := range []struct {
		max  int
		want int
	}{{0, 5}, {-1, 5}, {3, 3}, {5, 5}, {9, 5}} {
		got := limitTotalPairs(all, c.max)
		if len(got) != c.want {
			t.Fatalf("limitTotalPairs(max=%d) len=%d want %d", c.max, len(got), c.want)
		}
	}
	if got := limitTotalPairs(all, 2); got[0] != 1 || got[1] != 2 {
		t.Fatalf("截取应保留前缀: %v", got)
	}
}
