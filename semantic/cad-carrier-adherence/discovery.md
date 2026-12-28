# Discovery
None of these returns business values. Logical names are mapped in `bindings/`.

1. **Weeks loaded:** distinct `week` from `adherence`, newest first.
2. **Latest closed week:** the newest week whose Sunday is on or before the
   latest day loaded. A later week is still open and is never judged.
3. **Lanes and carriers with an allocation:** distinct `lane`, `carrier` from
   `adherence` where `has_allocation` is true.
4. **Lanes with no allocation on file:** the same where it is false. List them as
   a data gap, not as a loss.
