import { lstat } from "node:fs/promises";
import { isAbsolute } from "node:path";
import type { ExtensionAPI } from "@oh-my-pi/pi-coding-agent";

const HELPER = process.env.DOTLINE_RECEIPT_HELPER;
const ID = /^[0-9a-f]{32}$/;
type State = "pending" | "confirmed" | "unknown" | "unavailable" | "invalid";

export default function dotlineReceipts(pi: ExtensionAPI) {
  async function receipt(input: string, signal?: AbortSignal) {
    const id = input.trim();
    if (!ID.test(id)) {
      return { state: "invalid" as State, text: "Give the 32-character Dotline receipt ID." };
    }
    let state: State = "unavailable";
    try {
      // The operator configures one trusted local helper out of band.
      // The only input from the tool or slash command is the validated ID.
      if (HELPER && isAbsolute(HELPER) && typeof process.getuid === "function") {
        const info = await lstat(HELPER);
        if (info.isFile() && info.uid === process.getuid() && (info.mode & 0o022) === 0) {
          const result = await pi.exec("/usr/bin/python3", ["-I", "-B", HELPER, "status", id], {
            timeout: 3000,
            signal,
          });
          if (result.code === 0 && !result.killed && !result.stderr.trim()) {
            switch (result.stdout.trim()) {
              case "queued": state = "pending"; break;
              case "delivered": state = "confirmed"; break;
              case "not queued": state = "unknown"; break;
            }
          }
        }
      }
    } catch {
      // A missing or unreachable receipt source is not a failed delivery.
    }
    const labels: Record<State, string> = {
      pending: "Queued; Dot delivery is not confirmed. Check the same ID later.",
      confirmed: "Confirmed by your Dot; the private chat post was accepted. Not a read receipt.",
      unknown: "No receipt found; delivery is unconfirmed. Don't resend automatically.",
      unavailable: "Receipt lookup unavailable; delivery is unconfirmed. Don't resend automatically.",
      invalid: "Invalid receipt ID.",
    };
    return { id, state, text: `${id}: ${labels[state]}` };
  }

  pi.registerTool({
    name: "dotline_status",
    label: "Dotline Receipt",
    description: "Read the delivery receipt for a Dotline notice you already sent. Does not send or retry.",
    approval: "read",
    parameters: pi.zod.object({ receipt_id: pi.zod.string().regex(ID) }),
    async execute(_callId, { receipt_id }, signal) {
      const result = await receipt(receipt_id, signal);
      return {
        content: [{ type: "text", text: result.text }],
        details: { receipt_id: result.id, state: result.state },
      };
    },
  });

  pi.registerCommand("dotline-status", {
    description: "Check a Dotline receipt by ID without sending anything",
    async handler(args, ctx) {
      const result = await receipt(args);
      ctx.ui.notify(result.text, result.state === "invalid" || result.state === "unavailable" ? "warning" : "info");
    },
  });
}
