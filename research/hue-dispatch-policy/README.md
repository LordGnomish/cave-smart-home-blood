# Blood synthetic Hue one-shot dispatch policy

Independent pure transition candidate, based on the 32 named fixture cases
from the Rattle public draft C/SQLite comparator. This is separate from the
existing native Hue receipt gate in main.blood: it does not duplicate its
decoder, invoke it or authenticate a real receipt. The public draft revision
reviewed for the interface is 30e95f12aecdeb7620fb630b58ec85e59e929c18.
All package capabilities and test capabilities are empty.

Typed inputs use the same narrow authority/receipt/proposal subset: scope,
configuration/receipt/emission and authority digests, snapshot and lease/fence,
observation and intent sequences, pairing/policy epoch and deadlines, controller,
resource, binding/profile, explicit power on/off. Fixture attempt names map to
the positive integer IDs 1 and 2. Hex fixture digests map to 4 repeated u64
words; no digest verification is claimed.

The model admits an exact fresh request, advances authority and cursor, and
creates PENDING (0) with a single current-invocation witness; exact historical
repeat never returns a witness. Claim checks original receipt, current authority,
clock, epoch and deadline and moves to UNCERTAIN (2). The caller would have to
durably persist this before any actual operation, but this package has no
persistence adapter. The private synthetic effect evaluator checks the same
facts again and models the fake observed effect. UNKNOWN, no reaction, or wrong
readback never yields success. Only a separate exact newer observation projects
OBSERVED (3). Restart scenarios revoke the in-memory witness and only inspect
historical state/readback. A pending/uncertain record blocks replacement attempts.
The pure model retains exactly one journal record and conservatively denies
even a new attempt after observation rather than overwrite history. Actual
multi-record retention and validated recovery/unlock policy are future work.

The witness is a conditional, local model value, not authentication or a durable
lease; a trusted external adapter would need to guarantee invocation uniqueness
and atomic claim persistence. There is no physical command, network, SQLite,
file operation, provider, cryptography, external writer exclusion, actual
process restart, or power-loss test. Simulated restart state transitions are
not proof of durable persistence. The independent Rattle C comparator actually
killed child processes with separate fixture SQLite stores; that evidence
belongs ONLY to the C fixture. No device writes or production readiness.

Run on the verified Blood 0.0.23 compiler and existing Clang 19.1.7:
    blood check --all-errors
    blood lint
    blood test main.blood --list
    BLOOD_NO_VERDICT_CACHE=1 BLOOD_CC=clang blood test main.blood --engine native

Actual result: check OK, lint 0; all 32 distinct expected tests discovered,
native picked/executed/passed=32, failed/skipped/refused=0, cache bypassed.
The neutral JSON is a transcription from C fixture semantics, not an
executable parser input. Tests use literal typed overrides generated from
that manifest, and expected results occur only in independent assertions.
The policy does not read the manifest. The exact manifest checksum and test
names are recorded for audit.
