# Optional: wake a Dot with a private GitHub signal

Start with [Dotline’s local inbox and scheduled check](../README.md#incoming-messages-while-your-dot-is-idle). The quick start still needs no extra install, GitHub credential, or network listener. This optional setup is for faster notices while the Dot is idle. It adds a small sender on the worker host and a GitHub event subscription.

## What goes where

1. The OMP receiver verifies and saves the notice in its local inbox.
2. A separate sender reads only pending status and creates a short-lived random wake token. It saves that token locally, then posts the token to one pull request in a dedicated private GitHub repo.
3. A Dot task subscribed to comments on that exact PR wakes. It verifies the comment and checks the token with the worker over the same authorized route the local check uses.
4. The Dot reads the actual notice from the local inbox. It reports it privately and acknowledges it only after delivery. The scheduled check remains the fallback.

No notice text, priority label, OMP session ID, project name, host address, or credential belongs in the GitHub signal. GitHub still sees the private repository, account, and event timestamps; the event is not metadata-free. Nothing needs a new inbound port. The worker and Dot’s authorized route must still be reachable.

## Set it up

1. **Verify local delivery first.** Test a dedicated Plan-mode receiver and a real scheduled check. Keep this working path unchanged.
2. **Make one private test destination.** Use a dedicated private repository and one open PR with a dummy file. Verify the Dot’s connected GitHub app can read that exact repo and PR. If it can’t, grant access only to this repo, not all your repositories.
3. **Configure the wake subscription.** Ask the Dot to subscribe only to new conversation comments on that exact PR. Check the immutable repo ID, exact PR number, actual comment author, fresh timestamp, and strict token format. A PR author filter is not a commenter filter. Treat the comment as a wake hint, not permission to run anything. Confirm the token exists in the local sender’s short-lived receipts before reading the inbox.
4. **Give the sender a narrow credential.** Create a [fine-grained GitHub token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) with an expiry, select only the wake repo, and grant [Pull requests: read and write](https://docs.github.com/en/rest/issues/comments#create-an-issue-comment). Leave other permissions off except GitHub’s required read-only Metadata. Save it on the worker with a hidden prompt and private permissions. Never paste it into chat, a workflow document, a command argument, or Git.
5. **Keep the sender separate.** The OMP receiver stays local-only and has no credential. The wake sender needs outbound HTTPS to GitHub only. Store the short-lived token before sending, allow only the fixed private destination, and fail closed if its identity or privacy changes. Coalesce bursts, set a rate limit, and leave failed signals to the local fallback. Deduplicate by the local notice ID across both paths.
6. **Test before enabling ongoing sends.** Post one dummy signal, observe the genuine event wake, verify the worker read over SSH, and time the whole path. A successful comment is not proof of a wake. Then test one harmless OMP notice; confirm one private delivery, a matching local acknowledgment, and no duplicate when the next scheduled poll runs.

The fast wake and scheduled poll use the same authorized route to read the worker’s inbox. A GitHub comment can wake the Dot, but it cannot reconnect a disconnected desktop or reach an offline worker. The receiver can keep queuing, within its capacity, only while it is running and reachable by the local OMP sessions. Follow the [post-update smoke checklist](../README.md#after-a-desktop-update-or-restart) after reconnecting. Do not send secrets through either path.

If you opt into [priorities and digests](priorities.md), let the Dot assess priority after it reads the private notice, not from the GitHub signal. The scheduled check still handles urgent notices that miss the fast wake.

If only the GitHub connector or credential fails, keep scheduled retrieval in place. To return to local-only, the owner can disable the optional sender and its event subscription; if retiring the bridge, revoke its repo-only token. Don’t discard pending notices as part of recovery.

Measure your own setup from enqueue to private delivery. A wake signal is not a delivery or latency guarantee, and the event subscription is not a built-in OMP or IRC integration. The [optional OMP receipt lookup](receipts.md) reads the local acknowledgment, not the GitHub signal.
