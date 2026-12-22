# Ultron, CodeNomad and NomadWorks: integration review

Date: 2026-12-22. Reviewed: OpenUltron `feat/voice-bubble-orb` at `9db59f7`, the CodeNomad fork `starwarp` at `f06c2289d`, NomadWorks plugin 0.1.0, and upstream CodeNomad v2 from local refs dated 2026-12-21.

## Verdict

**Ultron cannot meet the five objectives on its own, and should not try to.** It is a good channel gateway and voice front end. It has no link to CodeNomad sessions or NomadWorks tasks, and its workflow and agent-to-agent parts keep state only in memory.

**Recommended design:** Ultron carries messages, CodeNomad owns identity, sessions and tasks, one orchestrator owns task state, and NomadWorks supplies the method and the task documents.

**Before any integration work, fix four safety defects in the CodeNomad fork** (S1 to S4). Connecting about 30 chat channels to today's fork could give more people a way to trigger them.

| Objective | Ultron today | CodeNomad fork today | Official facility | Can Ultron provide it? |
|---|---|---|---|---|
| Channel registration | About 30 adapters set up by config; bindings only to its own agents | Fixed list of five sources; nothing can register | v2 Telegram pairing and Direct threads | Partly: adapters yes, registry no |
| Session monitoring | Read-only view of its own chats | 30-second poll; no busy or idle state for OpenCode | OpenCode status and events; v2 event stream | Partly: chats only |
| Task workflow | In-memory engine, no HTTP route | Writes task files; nothing starts the work | NomadWorks workflows; v2 Missions | No |
| Session and agent messaging | Queue to its own agents only | Durable inbox, but only for the local engine | `nomadflow_*` tools; Mission reports; Direct | No |
| State machine | None for CodeNomad tasks | Status names without enforced transitions | v2 Missions: revisions, lock, recovery | No |

## How the system works today

1. **Channels to Ultron.** An adapter or webhook calls `ChannelBridge.handle_incoming`. The message goes to a slash command or to Ultron's own model, and the reply goes back to the channel. It never reaches a CodeNomad session.
2. **Ultron to CodeNomad.** CodeNomad polls `/v1/ultron/monitor/*` every 30 seconds and shows the result. The flow is one-way and read-only. Ultron also offers a live event stream there, which CodeNomad does not use.
3. **CodeNomad to NomadWorks.** The bridge writes a Markdown file into `tasks/todo` and watches it. No code starts a session to do the task. The approved design for that (SCR-2026-12-05-003, tasks 014 and 015) is not implemented.
4. **NomadWorks to OpenCode.** The official plugin does create real sessions through `nomadflow_run_workflow` and reports back to the manager session. The bridge does not call it.

The fork therefore has **four separate orchestration paths** that share no state: the DAG engine, the workflow executor, the task-file bridge and the local-engine `WorkflowSupervisor`. Only the last one recovers unfinished work after a restart.

## Safety defects to fix first

"Reproduced" means I ran the code in a throwaway repository with network calls stubbed. "Read" means found by reading the code only. Paths are under `packages/server/src/` in CodeNomad.

| ID | Defect | Where | Evidence |
|---|---|---|---|
| S1 | **OpenAI voice runs destructive tools with no guard.** `git_commit_push`, `trigger_deploy` and `rollback_deploy` are offered to the model and executed directly. The Deepgram and Ultron voice paths refuse the same tools. | `plugins/tokidapp/concierge/openai-realtime-exec.ts:15`, `:99`, `:104`, `:155` | Reproduced for `trigger_deploy` |
| S2 | **A failed deploy call erases work.** If the deploy request hits a network error, the engine runs `git reset --hard` to the previous commit and force-pushes. The commit and all uncommitted edits were lost, locally and on the remote. An HTTP 500 from the same hook counts as success. | `plugins/tokidapp/orchestrator/dag-engine.ts:137`, `rollback.ts` | Reproduced (500 case: read) |
| S3 | **Approval steps do not stop the workflow executor.** An approval node is marked `COMPLETED` and the next step runs. Every tool step is also marked complete without being run. | `plugins/tokidapp/workflow-executor.ts:131` to `:138` | Reproduced |
| S4 | **Voice approval gates approve themselves.** The gate checks the approval node's own tool name (`approve`), which is never on the destructive list. With `intentType: "deploy_only"`, both voice engines committed, pushed and called the deploy hook. | `openai-realtime-exec.ts:365`, `deepgram-realtime-exec.ts:245`, `:260` | Reproduced |

**How likely is S4?** It is currently hidden by a second bug. The tool schema offers `DEPLOY_ONLY` and `FULL_DEPLOY`, but the templates are named in lowercase, so the schema's own values fall back to a harmless four-step read-only template. Voice then says "Orchestration complete" although nothing was deployed. Fixing only the spelling would expose S4. Only the OpenAI tool list advertises `orchestrate`.

## Correctness findings

### Task and workflow state

| ID | Finding | Where | Evidence |
|---|---|---|---|
| T1 | Delegated tasks have no worker. The bridge creates the file and waits, with no timeout. If no agent picks it up, the step never ends. | `server/routes/nomadworks-bridge-watch.ts:15` | Read |
| T2 | Only one watcher per task works. A second one gets no events, and closing it stops the first. | `nomadworks-bridge-watch.ts:88` | Reproduced |
| T3 | Any transition is allowed. A completed task moved back to `in_progress`. | `nomadworks-bridge-progress.ts:78` | Reproduced |
| T4 | A task moved to `done/` loses its graph update and its evidence link, because both look only in `todo/`. | `nomadworks-bridge-progress.ts:16`, `nomadworks-bridge-tasks.ts:214` | Graph update reproduced; evidence link read |
| T5 | DAG retries never happen: one attempt with `maxRetries` set to 2. | `dag-engine.ts:318` | Reproduced |
| T6 | A failed DAG is still saved as `completed`. | `dag-engine.ts:230` | Reproduced |
| T7 | An unknown tool counts as success. | `dag-engine.ts:555` | Reproduced |
| T8 | User text goes into a shell command (`rg` search, commit message) without safe quoting. | `dag-engine.ts:469`, `:526` | Read |

### Monitoring

| ID | Finding | Where | Evidence |
|---|---|---|---|
| M1 | OpenCode sessions always have `status: null` and child sessions are dropped, so nobody can see what is busy, blocked or waiting for approval. | `monitor/collectors/opencode.ts:97`, `:107` | Read |
| M2 | Each outage alerts once. The same alert never fires again until CodeNomad restarts. | `monitor/service.ts:141` | Read |
| M3 | Ultron can show as "up" with no channels when its monitor routes fail but `/health` works. | `monitor/collectors/ultron.ts:187` | Read |
| M4 | Ultron gives every channel the same combined health, so one dead adapter looks fine. | [monitor_routes.py:48](../../src/ultron/server/monitor_routes.py) | Read |
| M5 | Ultron's "read-only" thread route creates a session row for any unknown sender. | [monitor_routes.py:86](../../src/ultron/server/monitor_routes.py) | Reproduced |

### Ultron messaging

| ID | Finding | Where | Evidence |
|---|---|---|---|
| U1 | The research path receives only the latest message, so it loses the conversation. | [channel_bridge.py:286](../../src/ultron/server/channel_bridge.py) | Read |
| U2 | The five-minute notification limit is shared by all agents, so one agent's alert can suppress another's. | [channel_bridge.py:351](../../src/ultron/server/channel_bridge.py) | Read |
| U3 | A message is silently dropped if its session row does not exist yet. | [session_store.py:121](../../src/ultron/server/session_store.py) | Reproduced |
| U4 | `/agent` commands have no per-sender permission check. Telegram has an allow-list, but an empty one admits everyone. | `channel_bridge.py`, [telegram.py:504](../../src/ultron/channels/telegram.py) | Read |
| U5 | The A2A server is never mounted, and the workflow engine has no route, no approval step and no resume. Its condition steps do not change which steps run next. | [a2a/server.py](../../src/ultron/a2a/server.py), [workflow/engine.py](../../src/ultron/workflow/engine.py) | Read |

## Are the official facilities sound?

**NomadWorks plugin 0.1.0: sound as a method, not as a state store.** It creates real sessions and notifies the manager session. It tracks active workflows in memory, so a restart loses them. It allows one implementation workflow per shared worktree and does not enforce task transitions. It is installed without a pinned version. The official package reads `.codenomad/nomadworks.yaml`, while the starworld setup also has a `.nomadworks` folder, so confirm which file is live.

**CodeNomad v2 Missions: the best match for tasks and orchestration.** Its documentation describes nested missions, dependencies, revision checks, a per-project lock, stored state, restart recovery, schedules, and reports that wake the parent. One limit matters: the help page says playbook steps, roles and review order are *instructions to the model that CodeNomad does not enforce*. Mandatory approvals still need a hard gate. Its Product delivery playbook is adapted from the NomadWorks method, so moving task state there keeps the way of working.

**CodeNomad v2 Direct and Telegram bridge: the right pattern for channels.** They provide one-time pairing codes, a revocable identity per chat, threads bound to one session, safe retries and a visible delivery status. Approvals stay in their own controls. Telegram is the only external channel, so Ultron's adapters would add real value here.

**The fork cannot simply merge v2.** The fork is 491 commits ahead of `upstream/dev` and 5,702 behind, and upstream was rewritten in Rust. Adoption means running v2 beside the fork or porting features to it.

**`WorkflowSupervisor` is the soundest orchestration code in the fork.** It has a durable inbox, restart recovery and one session per runner. It only serves the local engine, and a message can be delivered twice.

## Target design

### One owner for each concern

| Concern | Owner | Everyone else |
|---|---|---|
| Channel connection, voice, message formatting | Ultron | Never talks to a provider directly |
| Channel registry, pairing, sender identity | CodeNomad | Ultron presents a channel ID and sender |
| Sessions and their live status | OpenCode, exposed by CodeNomad | Reads events; does not guess |
| Task state and transitions | One orchestrator in CodeNomad | Requests a transition; never writes state |
| Roles, method, task documents, evidence | NomadWorks | Task files are a view of the state, not its source |
| Approvals | CodeNomad approval service | Chat or voice may ask, never decide by default |

### The contract between Ultron and CodeNomad

Extend the existing `/api/agent-sessions` API. It already has scoped keys, validation and an audit log. It still needs four things: a chosen workspace (today it takes the first ready one), stored records (today at most 100, in memory), replies to an existing session, and status that keeps updating after an approval wait.

1. **Register.** Ultron registers a channel with its type, account, capabilities and its own health.
2. **Pair.** A person links a chat with a one-time code. CodeNomad stores a revocable identity with scopes such as `read`, `reply` and `dispatch`.
3. **Inbound.** Ultron sends `channelId`, `senderId`, `threadId`, `clientMessageId` and `text`. The same `clientMessageId` never creates a second task. An unknown or ambiguous target is refused.
4. **Outbound.** CodeNomad sends numbered events that Ultron can replay after a disconnect, and Ultron reports `delivered` or `failed`.
5. **Approve.** An approval request carries its own ID and expiry. A chat reply is not an approval.

### The task state machine

Use the states already defined in `docs/core/orchestrator_dispatch_protocol.md`, and enforce them in code.

| From | Allowed next | Condition |
|---|---|---|
| `ASSIGNED` | `SPAWNED`, `CANCELLED` | A session ID must exist before `SPAWNED` |
| `SPAWNED` | `IN_PROGRESS`, `FAILED`, `CANCELLED` | Fails if no heartbeat arrives in time |
| `IN_PROGRESS` | `BLOCKED`, `REVIEW`, `FAILED`, `CANCELLED` | Only the assigned session may report |
| `BLOCKED` | `IN_PROGRESS`, `FAILED`, `CANCELLED` | Needs an answer or an approval ID |
| `REVIEW` | `COMPLETED`, `IN_PROGRESS`, `FAILED`, `CANCELLED` | `COMPLETED` needs evidence |
| `COMPLETED`, `FAILED`, `CANCELLED` | None | Rework creates a new linked task |

Every change states the revision it expects and is rejected if the task has moved on. State and its event are saved together, so a restart loses neither. An unknown tool, a missing handler or an unanswered approval must end in `FAILED` or `BLOCKED`, never `COMPLETED`.

## Options

| Option | Gains | Costs | Verdict |
|---|---|---|---|
| A. Extend the fork: generalise `WorkflowSupervisor` | Keeps all fork features | You build and maintain what v2 already documents | Fallback |
| B. Run v2 beside the fork; Missions owns tasks | Uses the official state, recovery and messaging | Two products for a while; fork features need porting | **Preferred, after a trial** |
| C. Make Ultron the orchestrator | One Python service | Adds a fifth orchestration path with no session link, storage or approvals | Reject |

The registry and message contract are needed under both A and B, so that work is safe to start before choosing.

## Plan

1. **Make it safe.** Fix S1 to S4. Done when each reproduction in this review becomes a passing test that proves refusal.
2. **Make it truthful.** Fix T2 to T7 and M1 to M5. Done when no failed or unrun step can appear as complete.
3. **Connect channels.** Build registration, pairing, inbound messages and replies for one channel, preferably Telegram. Done when a paired chat can start, follow and answer one session, and an unpaired chat is refused.
4. **Trial v2 Missions.** Run one real NomadWorks task through it, restart midway, and test a mandatory approval. Then choose A or B.
5. **Remove duplicates.** Retire the workflow executor and the DAG engine once the chosen orchestrator covers their uses.

## Decisions needed

1. **Who owns orchestration: option A or B?** Recommendation: B, if the step 4 trial passes.
2. **May voice ever push or deploy?** Recommendation: it may request; a person approves on screen.
3. **Which channel goes first?** Recommendation: Telegram, because the official bridge gives a reference to compare against.

## Test results and limits

| Suite | Result |
|---|---|
| CodeNomad: monitor, bridge watchers, workflows, agent sessions (7 files) | 113 passed |
| Ultron: bridge, webhooks, session store, OAuth URL, monitor (7 files) | 60 passed, 3 failed |

- **The three Ultron failures are real.** All are in `tests/server/test_monitor_routes.py`, added in `465053a`. The tests store a message before a session exists, which triggers U3. The monitor routes therefore have no passing tests.
- **Ultron tests ran on a small stand-in for pytest**, because pytest is not installed and the package index was blocked. Repeat them with real pytest.
- **Three CodeNomad workflow tests failed at first** because the sandbox's temporary folder is a symbolic link. All passed with the real path.
- **One test launched the real `vercel deploy --prod --yes`** (this is how S1 was confirmed). It ran in the throwaway repository and network access was blocked, so nothing was deployed.
- **Upstream v2 was assessed from its documentation, not run.** The latest published NomadWorks version was not checked, because the registry was blocked.
- **Not tested:** live channels, a running Ultron server, or real OpenCode sessions.
