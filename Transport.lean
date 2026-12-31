import Chain

/- The phase interface uses scalar envelopes. The pointwise transistor
   inequalities, their integrals, and the extracted rows remain hypotheses. -/
namespace Comparison
open Set

structure Phase where
  T : ℝ
  eps : ℝ
  radius : 0 < eps
  wall : ℝ → ℝ
  gap : ℝ → ℝ
  cw : Continuous wall
  cg : Continuous gap
  drift : ∀ b ∈ Icc 0 T,
    (∀ t ∈ Icc 0 b, wall t ≤ 0 ∧ gap t ≤ eps) →
    ∀ a ∈ Icc 0 b, (∀ t ∈ Icc a b, 0 ≤ gap t) → gap b ≤ gap a
  exclude : ∀ b ∈ Icc 0 T,
    (∀ t ∈ Icc 0 b, wall t ≤ 0 ∧ gap t ≤ 0) → wall b < 0

def Entry (p : Phase) := p.wall 0 < 0 ∧ p.gap 0 ≤ 0
def Safe (p : Phase) := ∀ t ∈ Icc 0 p.T, p.wall t < 0 ∧ p.gap t ≤ 0

theorem confinement (p : Phase) (init : Entry p) : Safe p := by
  intro t ht
  by_contra failure
  let d := if 0 < p.gap t then min p.eps (p.gap t) else p.eps
  have dp : 0 < d := by
    unfold d
    split
    · exact lt_min p.radius (by assumption)
    · exact p.radius
  have de : d ≤ p.eps := by
    unfold d
    split
    · exact min_le_left _ _
    · exact le_rfl
  let h := fun s => max (p.wall s) (p.gap s - d)
  have ch : Continuous h := p.cw.max (p.cg.sub continuous_const)
  have hs : h 0 < 0 := max_lt init.1 (sub_neg.mpr (init.2.trans_lt dp))
  have he : 0 ≤ h t := by
    by_cases k : 0 < p.gap t
    · exact le_max_of_le_right (sub_nonneg.mpr (by simp [d,k]))
    · exact le_max_of_le_left (le_of_not_gt (fun e => failure ⟨e, le_of_not_gt k⟩))
  -- Reverse time so the last zero becomes the first contact.
  obtain ⟨u,hu,eq,pre⟩ := Chain.lastCross (fun s => -h (-s))
    (ch.comp continuous_id.neg).neg (show -t ≤ (0:ℝ) by linarith [ht.1])
    (show -h (- -t) ≤ 0 by rw [neg_neg]; linarith)
    (show 0 ≤ -h (-0) by rw [neg_zero]; linarith)
  have ub : -u ∈ Icc (0:ℝ) p.T := ⟨by linarith [hu.2],by linarith [hu.1,ht.2]⟩
  have prior : ∀ v ∈ Icc (0:ℝ) (-u), p.wall v ≤ 0 ∧ p.gap v ≤ d := by
    intro v hv
    have e : 0 ≤ -h (- -v) := pre (-v) ⟨by linarith [hv.2],by linarith [hv.1]⟩
    rw [neg_neg,neg_nonneg] at e
    have z := max_le_iff.mp e
    exact ⟨z.1,sub_nonpos.mp z.2⟩
  have safe : ∀ v ∈ Icc (0:ℝ) (-u), p.wall v ≤ 0 ∧ p.gap v ≤ 0 := by
    intro v hv
    refine ⟨(prior v hv).1,?_⟩
    by_contra! pos
    obtain ⟨a,ha,zero,up⟩ := Chain.lastCross p.gap p.cg hv.1 init.2 pos.le
    have fall := p.drift v ⟨hv.1,hv.2.trans ub.2⟩ (by
      intro s hvs
      obtain ⟨w,f⟩ := prior s ⟨hvs.1,hvs.2.trans hv.2⟩
      exact ⟨w,f.trans de⟩) a ha up
    exact (not_le.mpr pos) (fall.trans zero.le)
  have strict : h (-u) < 0 := max_lt (p.exclude (-u) ub safe)
    (sub_neg.mpr ((safe (-u) ⟨ub.1,le_rfl⟩).2.trans_lt dp))
  change -h (-u) = 0 at eq
  linarith

theorem repeated (p : ℕ → Phase) (read : ℕ → Prop)
    (start : Entry (p 0)) (step : ∀ i, Safe (p i) → read i ∧ Entry (p (i+1))) :
    ∀ i, read i := by
  have all : ∀ i, Entry (p i) := by
    intro i
    induction i with
    | zero => exact start
    | succ j ih => exact (step j (confinement _ ih)).2
  exact fun i => (step i (confinement _ (all i))).1

/- Transport each winning floor, retaining its own drop and rate. -/
theorem shiftedGrid {z : ℝ → ℝ} (cz : Continuous z) (l q r d : ℕ → ℝ)
    {c : ℝ} (cap : c ≤ 3.30)
    (base : l 0 ≤ -1.85 - 3.20*1.05)
    (init : -1.85 - c*1.05 ≤ z (Chain.tick 0))
    (row : ∀ i, i < 186 → 0 ≤ d i ∧ d i ≤ 1.35 ∧ 0 ≤ r i ∧
      l i ≤ l (i+1) ∧ l (i+1) ≤ min (q i) (l i + r i))
    (flow : ∀ i, i < 186 → ∀ b ∈ Icc (Chain.tick i) (Chain.tick (i+1)),
      ∀ u ∈ Icc (Chain.tick i) b,
        (∀ v ∈ Icc u b, z v ≤ q i + (3.20-c)*d i) →
        r i * (b-u) ≤ z b - z u)
    (i : ℕ) (hi : i < 186) {t : ℝ} (ht : t ∈ Icc (Chain.tick i) (Chain.tick (i+1))) :
    l i - 0.135 ≤ z t := by
  apply Chain.gridBound cz (fun j => l j - 0.135) (fun j => q j + (3.20-c)*d j) r
    (by linarith) _ flow i hi ht
  intro j hj
  obtain ⟨lo,up,pos,inc,h⟩ := row j hj
  have dc := mul_le_mul_of_nonneg_right (show (-0.10:ℝ) ≤ 3.20-c by linarith) lo
  obtain ⟨a,b⟩ := le_min_iff.mp h
  exact ⟨pos,by linarith,le_min (by linarith) (by linarith)⟩

theorem levels {m v cx cy x y z q l : ℝ}
    (mn : 0.95 ≤ m) (rail : m ≤ v ∧ v ≤ m+0.0255)
    (bottomX : 3.10 ≤ cx) (bottomY : 3.10 ≤ cy) (topY : cy ≤ 3.30)
    (reserve : 0.980 < l) (moved : l - 0.135 ≤ z)
    (high : x ≤ 0.8*v → z ≤ cx*(x-m)+1.340)
    (weak : q ≤ 0.01*cy - 0.750 + 65*0.00232 + 65*0.00312 + 60*0.00412)
    (low : 0.190 ≤ y → 0.190*cy - 0.700 ≤ q) :
    0.8*v < x ∧ y < 0.2*v := by
  constructor
  · by_contra! h
    have a : x-m ≤ -0.169 := by linarith [rail.2]
    linarith [high h, mul_le_mul_of_nonneg_left a (show 0 ≤ cx by linarith)]
  · by_contra! h
    have b := low (by linarith [rail.1])
    have ceiling : q ≤ -0.1162 := by linarith only [weak, topY]
    linarith only [b, ceiling, bottomY]

theorem originalHigh {m v cx x z : ℝ}
    (mn : 0.95 ≤ m) (rail : v ≤ m+0.0255)
    (bottom : 3.15 ≤ cx) (reserve : 0.810 < z)
    (high : x ≤ 0.8*v → z ≤ cx*(x-m)+1.340) : 0.8*v < x := by
  by_contra! h
  have a : x-m ≤ -0.169 := by linarith
  linarith [high h, mul_le_mul_of_nonneg_left a (show 0 ≤ cx by linarith)]

theorem resetMargins {c : ℝ} (a : 3.10 ≤ c) (b : c ≤ 3.30) :
    1.85 < 0.30*c + 0.99 ∧ 1.75+0.010*c+194*0.00007 < 1.85 ∧
    1.83+194*0.00007 < 1+0.30*c ∧ 1.05*c+1.85+0.70 < 27*0.225 ∧
    0.10*c-1.05 < -0.70 ∧ 0.010*c-1.29 < -1.22 ∧ (1.22 : ℝ) < 0.70+31*0.0174 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, by norm_num⟩
  all_goals linarith

#print axioms confinement
#print axioms repeated
#print axioms shiftedGrid
#print axioms levels
#print axioms originalHigh
#print axioms resetMargins
end Comparison

namespace Comparison
open Set Chain

/- A single successful knot suffices, even at the closed right endpoint.
   This uses the real-time bound returned by shiftedGrid (or gridBound
   with zero loss). No assumption on the shape of a trace between ticks. -/
theorem throughLast {l : ℕ → ℝ} {z : ℝ → ℝ} {loss floor : ℝ}
    {k : ℕ} (hk : k < 186) (start : floor < l k)
    (progress : ∀ i, i < 186 → l i ≤ l (i+1))
    (slab : ∀ i, i < 186 → ∀ t ∈ Icc (tick i) (tick (i+1)), l i - loss ≤ z t)
    (t : ℝ) (ht : t ∈ Icc (tick k) (tick 186)) : floor-loss < z t := by
  have advance : ∀ n : ℕ, k ≤ n → n < 186 →
      floor < l n ∧ (t ≤ tick (n+1) → floor-loss < z t) := by
    intro n
    induction n with
    | zero =>
      intro le _
      have eq := Nat.eq_zero_of_le_zero le
      subst k
      exact ⟨start, fun upper => lt_of_lt_of_le (sub_lt_sub_right start loss)
        (slab 0 hk t ⟨ht.1,upper⟩)⟩
    | succ m ih =>
      intro le lim
      rcases le.eq_or_lt with eq | strict
      · subst k
        exact ⟨start, fun upper => lt_of_lt_of_le (sub_lt_sub_right start loss)
          (slab (m+1) lim t ⟨ht.1,upper⟩)⟩
      have bound := Nat.lt_trans (Nat.lt_succ_self m) lim
      obtain ⟨lower, earlier⟩ := ih (Nat.le_of_lt_succ strict) bound
      have next := lower.trans_le (progress m bound)
      refine ⟨next,fun upper => ?_⟩
      rcases le_total t (tick (m+1)) with small | large
      · exact earlier small
      exact lt_of_lt_of_le (sub_lt_sub_right next loss) (slab (m+1) lim t ⟨large,upper⟩)
  exact (advance 185 (Nat.le_of_lt_succ hk) (by decide)).2 ht.2

theorem wideWindow {z : ℝ → ℝ} (cz : Continuous z) (l q r d : ℕ → ℝ)
    {c : ℝ} (cap : c ≤ 3.30)
    (base : l 0 ≤ -1.85 - 3.20*1.05)
    (init : -1.85 - c*1.05 ≤ z (tick 0))
    (row : ∀ i, i < 186 → 0 ≤ d i ∧ d i ≤ 1.35 ∧ 0 ≤ r i ∧
      l i ≤ l (i+1) ∧ l (i+1) ≤ min (q i) (l i + r i))
    (flow : ∀ i, i < 186 → ∀ b ∈ Icc (tick i) (tick (i+1)),
      ∀ u ∈ Icc (tick i) b,
        (∀ v ∈ Icc u b, z v ≤ q i + (3.20-c)*d i) →
        r i * (b-u) ≤ z b - z u)
    (knot : 0.980 < l 81) (t : ℝ) (ht : t ∈ Icc 425 530) :
    0.845 < z t := by
  have bounds : t ∈ Icc (tick 81) (tick 186) := by norm_num [tick]; exact ht
  have step := throughLast (loss := 0.135) (z := z) (by decide : 81 < 186) knot
    (fun i h => (row i h).2.2.2.1)
    (fun i h _ tm => shiftedGrid cz l q r d cap base init row flow i h tm) t bounds
  linarith only [step]

#print axioms throughLast
#print axioms wideWindow
end Comparison
