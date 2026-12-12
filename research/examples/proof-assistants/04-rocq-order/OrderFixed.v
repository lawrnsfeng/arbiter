(* Rocq twin of ../01-order-invariant/OrderFixed.lean: guarded refund. *)
Record order := { paid : bool; shipped : bool }.
Inductive act := Pay | Ship | Refund.

Definition init := {| paid := false; shipped := false |}.

(* One method call; None = the method throws. *)
Definition step (o : order) (a : act) : option order :=
  match a with
  | Pay    => if shipped o then None else Some {| paid := true; shipped := shipped o |}
  | Ship   => if paid o then Some {| paid := paid o; shipped := true |} else None
  | Refund => if shipped o then None else Some {| paid := false; shipped := shipped o |}
  end.

Definition shipped_paid (o : order) : Prop := shipped o = true -> paid o = true.

Inductive reachable : order -> Prop :=
  | r_init : reachable init
  | r_step o o' a : reachable o -> step o a = Some o' -> reachable o'.

Theorem inv_reachable : forall o, reachable o -> shipped_paid o.
Proof.
  intros o h; induction h as [| [p s] o' a _ ih hs].
  - unfold shipped_paid; simpl; discriminate.
  - unfold shipped_paid in *; simpl in ih.
    destruct a, p, s; simpl in hs; inversion hs; subst; simpl; auto; try discriminate.
  Show.  (* print what is left to prove *)
Qed.

Print Assumptions inv_reachable.
