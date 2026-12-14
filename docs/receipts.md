# Optional OMP receipt lookup

You can use the [temporary OMP relay](../README.md#give-this-repo-to-your-dot) without this extension. The extension is only for an **already working** private inbox whose owner can check a notice by its ID. It does not create an inbox, send a notice, wake a Dot, or acknowledge a notice.

## Know what the receipt proves

| Status | Meaning |
| --- | --- |
| Queued | The private inbox stored this ID; Dot delivery is not confirmed. |
| Confirmed | The Dot submitted the private chat post and the chat accepted it; the inbox subsequently recorded the acknowledgment. It does not say the human read it. |
| Unknown | There is no row for that ID right now. The receiver may not have written it yet, it may not have accepted it, or the receipt may have expired. |
| Unavailable | The status source cannot be read. Delivery is unconfirmed. |

If notices are [grouped into a digest](priorities.md), a queued receipt can stay queued until that digest is accepted. An urgent label is not an acknowledgment. An OMP transport receipt and an optional private GitHub wake token each prove a different step. Neither replaces this receipt. A lookup immediately after a native write can be too early; retain the exact same ID and check again. Don't automatically resend a notice on a timeout or an unknown result.

## Try it in one session

1. On the inbox machine, choose an existing owner-maintained, read-only Python status helper. It must accept `status <32 lowercase hex characters>` and print exactly `queued`, `delivered`, or `not queued` on success. A helper may adapt another local status command, but it must not enqueue, acknowledge, resend, or print the message. Only return `delivered` after your delivery path records the real acknowledgment. Do not point this extension at a helper from an untrusted directory.
2. Use an absolute path to the helper, a regular file owned by the OMP user and not writable by others. Keep it and its parent directories under the operator’s control. The extension uses local Linux `/usr/bin/python3`; no new server, port, account, or credential is needed. Start one disposable OMP session with the extension:

   ```sh
   DOTLINE_RECEIPT_HELPER=/absolute/private/path/receipt-helper.py \
     omp -e ./extensions/omp/dotline-receipts.ts
   ```

3. Keep using your existing authorized send route. Save the notice ID from that send. Type `/dotline-status <id>`, or have the agent call `dotline_status` with `{"receipt_id":"<id>"}`. The tool returns the ID and status only.
4. Verify one harmless notice: see it queue, confirm exactly one chat post, then check that same ID again. Verify fallback separately in a test inbox without fast wake, not by disabling the production path. Test an unknown ID too. Stop the disposable session to unload the extension.

In the initial OMP 19.4.5 pilot, the same genuine notice was confirmed by the tool after a fresh session started. The isolated fallback exercise did not interrupt production. Treat newer OMP versions as unverified until you repeat the smoke check.

See [AGENTS.md and workflow docs](agent-workflows.md) to make the lookup discoverable without adding it to every project.

To rerun the offline command checks from this repository: `python3 tests/omp-receipts.py /path/to/omp`. The test uses a disposable helper and never sends a notice.
