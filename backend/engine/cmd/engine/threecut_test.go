package main

import "testing"

// 三切 items：带 p 的 δ 不再计数，缺失的才进 missing；分组仍按来源 Δ_in 划分。
func TestPlanDeltaGroupsSplitsCachedAndMissing(t *testing.T) {
	p := 0.25
	items := []dItem{
		{dx: 0x2800, dy: 0x0010, delta: 0x840a8000, p: &p, pSource: "stp"},
		{dx: 0x2800, dy: 0x0010, delta: 0x860a8200}, // 缺 p → 现场枚举
		{dx: 0x0211, dy: 0x0a04, delta: 0x81088102, p: &p, pSource: "exact"},
	}
	groups := planDeltaGroups(items)
	if len(groups) != 2 {
		t.Fatalf("groups=%d，期望 2", len(groups))
	}
	g0 := groups[0]
	if g0.key.dx != 0x2800 || g0.key.dy != 0x0010 {
		t.Fatalf("组 0 来源=%04x/%04x", g0.key.dx, g0.key.dy)
	}
	if len(g0.indexes) != 2 {
		t.Fatalf("组 0 项数=%d，期望 2", len(g0.indexes))
	}
	if len(g0.missing) != 1 || g0.missing[0] != 0x860a8200 {
		t.Fatalf("组 0 missing=%08x，期望仅 860a8200", g0.missing)
	}
	g1 := groups[1]
	if len(g1.indexes) != 1 || len(g1.missing) != 0 {
		t.Fatalf("组 1 indexes=%d missing=%d，期望 1/0", len(g1.indexes), len(g1.missing))
	}
}

// μ 同理：带 q 的用已有值，缺失的才进 missing。
func TestPlanMuGroupsSplitsCachedAndMissing(t *testing.T) {
	q := -0.125
	items := []mItem{
		{lam: 0x00040004, mu: 0x00020000, q: &q, qSource: "exact"},
		{lam: 0x00040004, mu: 0x00020001},
		{lam: 0x00080008, mu: 0x00020000},
	}
	groups := planMuGroups(items)
	if len(groups) != 2 {
		t.Fatalf("groups=%d，期望 2", len(groups))
	}
	g0 := groups[0]
	if len(g0.indexes) != 2 || len(g0.missing) != 1 || g0.missing[0] != 0x00020001 {
		t.Fatalf("组 0 indexes=%d missing=%v", len(g0.indexes), g0.missing)
	}
	g1 := groups[1]
	if len(g1.indexes) != 1 || len(g1.missing) != 1 || g1.missing[0] != 0x00020000 {
		t.Fatalf("组 1 indexes=%d missing=%v", len(g1.indexes), g1.missing)
	}
}
