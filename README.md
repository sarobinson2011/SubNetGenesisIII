# SubNetGenesis III

**Can two measurements tell us when every available explanation is wrong?**

Genesis III constructs 16 possible queue rules. The adaptive policy chooses its second question after the first answer. A fixed comparator optimises both questions in advance. Each policy commits its forecasts before validation against 625 previously unseen four-job queues per world.

## Private Ubuntu experiment

Two worlds yielded one surviving rule each under adaptive measurement. A third limited the probe length, leaving two possibilities. Both were retained. In the fourth, two candidates explained the first observation and twelve explained the second. None explained both. The adaptive policy withheld its forecast. The fixed panel retained two candidates whose forecasts missed 394 of 625 outcomes in that world.

Across all 16 admissible rules with longer probes, adaptive questioning identified 16 and the fixed panel identified four. Neither could uniquely identify the rule with short probes.

The experiment tests a finite, known rule family in a deterministic simulator. It tests rejection of one specific broken assumption. It does not discover a replacement mechanism or establish general performance on live services.

## Reproduce

Run `python3 -IB build.py SubNetGenesisIII-rc1.zip` from the repository root. Expected SHA-256 is `25f6c0ab5b307a6ba089c5e419d3f6a156b23eb67667836ea47966adb4f553cf`.

[Criteria](kit/ANCHOR.md) · [Operator and independent replay instructions](kit/README.md)

Private operator receipts stay outside Git.
