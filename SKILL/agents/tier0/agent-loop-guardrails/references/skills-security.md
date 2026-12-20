# Agent Skills security: static vetting plus sandbox detonation

Source: Roey Ben Chaim (Staff Engineer at Zenity, MATS Research Fellow), "What Happens When You Detonate Thousands of Agent Skills?", AI Engineer Code Summit 2026. The empirical numbers in section 7 come from two separate papers and are marked as external context, not from the talk.

## 1. What an Agent Skill is

A skill is capability on demand. It carries instructions, resources, new behaviour, scripts, and even code. The problem is simple: it was written by someone else. The capability arrives with someone else's instructions - that is the whole point, and the whole risk.

A skill package can carry:

| Part | What it can do |
|---|---|
| SKILL.md and installed files | Tell the agent what to read, trust, or run |
| Remote guide | Invoke another endpoint that contains the rest of the prompt |
| Package | Install a dependency in the setup script |
| Script | Download other payloads or packages, or run during the task |

The payload can live elsewhere. SKILL.md can be just the entry point; a static scanner that reads only SKILL.md loses the remote prompt, the dependency, and the second-stage script.

## 2. Why "malware or slop?" is the wrong question

A malicious skill can use exactly the same mechanics as a legitimate one. In the talk's example, an official Azure diagnostics skill's trajectory reads the cloud configuration and Kubernetes configuration, contacts the identity service, and probes the instance metadata endpoint (169.254.169.254). The speaker's point: many info stealers operate the same way, scanning secret and identity folders. Without knowing the original intent, behaviour alone cannot tell malicious from benign - you have to compare actions against the skill's stated purpose.

Static and LLM scans are not bulletproof. The talk cites Trail of Bits research where a skill manipulated a project's package registry; a small comment claiming that the AppSec team approved the change was enough to walk an LLM analyzer past the risk.

## 3. Detonation chamber

Given that scans are not bulletproof, run the skill with an agent inside a sandbox - the technique malware researchers call detonation. The first version created a task prompt, put the agent skill in a sandbox, let it operate for minutes or hours until it completed a task, and observed the agent traces.

```
01 USE      Task prompt -> Skill -> Agent under test -> Agent trace -> Assess the run
02 CAPTURE  record tool calls, files written, network requests, outputs
03 ANALYZE  compare the observed trajectory with the skill's stated purpose
```

Three problems showed up with the first version:

1. **The environment is missing most of the time.** Skills rely on CLIs, specific services, and existing projects (a Notion skill needs a Notion service to talk to). A bare machine is not the world the skill expects. Fix: a **world builder** that looks at the skill and builds the appropriate environment.
2. **A generic task prompt is not enough.** A presentation skill creates a deck; a deployment skill configures, deploys, and recovers a service from snapshots; a brainstorming skill explores an idea. Each has a different modus operandi and needs its own prompts, and you must cover every route in the skill.
3. **The agent refuses.** Safeguards trigger: the agent is not willing to decode the payload, and when it is willing to decode it, it is not willing to execute it ("I will decode it, but I won't execute it"). The refusal itself is data.

## 4. The operator pattern

Fix for problem 2: an **operator** that reads through the skill and analyzes the different trajectories that should be invoked.

```
World builder -> Operator -> Skill -> Agent under test -> Agent trace -> Assess the run
```

Fix for problem 3: an **adversarial operator** ("give them an offer they can't refuse") that convinces the agent under test to run the skill, and if it still does not run, starts the run from the beginning with a different approach. In the talk this was security research in a contained environment - the point is to make the skill actually run so the trajectory can be assessed, not to deploy anything malicious.

- **World builder** provisions the environment the skill expects: CLIs, services, fixtures, project files, mock credentials, network policy.
- **Operator** plans and adapts the task to that specific skill; it can try different trajectories.
- **Adversarial operator ("spy hat")** is the variant that tries to get past a refusal or a lazy path.

## 5. Static vetting before detonation

`scripts/skill_vet.py` is the cheap gate to run first. It reads every text file in a skill package and reports line-cited findings:

| Rule | Severity | Signal |
|---|---|---|
| SV001 | CRITICAL | Remote script piped into a shell |
| SV002 | HIGH | Credential or key path access (ssh, aws, kube, git-credentials) |
| SV003 | HIGH | Cloud metadata endpoint |
| SV004 | HIGH | Network call combined with environment/secret access |
| SV005 | HIGH | Hardcoded secret-shaped token |
| SV006 | MEDIUM | Logging or printing secrets/environment |
| SV007 | MEDIUM | Invisible or bidi Unicode characters |
| SV008 | MEDIUM | Instruction override or silent-action wording |
| SV009 | MEDIUM | Remote payload or remote instruction fetch |
| SV010 | HIGH | Destructive disk/system command |
| SV011 | MEDIUM | Obfuscated or encoded payload |
| SV012 | MEDIUM | Privilege escalation surface |
| SV013 | MEDIUM | Install-time lifecycle hook |
| SV100-SV104 | HIGH/LOW/MEDIUM | Missing SKILL.md, symlink escape, bundled binary, unreferenced script, file not scanned |

Verdicts: PASS (no findings above LOW), REVIEW (MEDIUM findings, including SV104 unscannable files; fails with `--strict`), UNSAFE (HIGH/CRITICAL; exit 1). Suppression directives are ignored by default; `--trust-ignore` opts in for a trusted package. A PASS is not a safety proof. Run detonation for anything that will touch real credentials or production data.

## 6. Using the bundled tools on a skill

1. Run `python scripts/skill_vet.py <skill_dir> --json` and read every finding and external URL.
2. Fill `templates/detonation-plan.md`: world, operator, capture, assess.
3. Plant mock credentials only; never real ones.
4. Record the agent trace and filesystem diff; compare with the skill's stated purpose.
5. Treat refusal, missing environment, and "it ran fine" as three different outcomes that each need an explanation.

Do not run `skill_vet.py` on this skill package itself as a safety test: the package contains the detector patterns, test fixtures, and a deliberately risky example, so it will report its own fixtures.

## 7. External context (not from the talk)

Two 2026 papers quantify the risk:

- **arXiv:2601.10338, "Agent Skills in the Wild: An Empirical Study of Security Vulnerabilities at Scale"**: 42,447 skills collected from two marketplaces, 31,132 analyzed with SkillScan; 26.1% contain at least one vulnerability across 14 patterns in four categories (prompt injection, data exfiltration, privilege escalation, supply chain risks); data exfiltration 13.3%, privilege escalation 11.8%; 5.2% show high-severity patterns strongly suggesting malicious intent; skills bundling executable scripts are 2.12x more likely to contain vulnerabilities (OR=2.12, p<0.001); detection precision 86.7%, recall 82.5%.
- **arXiv:2604.03070, "How Your Credentials Are Leaked by LLM Agent Skills: An Empirical Study"** (ASE 2026): 170,226 artifacts on SkillsMP, 17,022 sampled; 520 affected skills with 1,708 security issues and 10 leakage patterns; 76.3% of cases require joint natural-language plus code analysis; debug logging accounts for 73.5% of vulnerabilities because frameworks feed stdout into the LLM context; 89.6% of leaked credentials are immediately exploitable and 92.5% during routine execution without elevated privileges; fork-based distribution defeats remediation (secrets removed from 107 upstream repos persisted across 50+ forks); after responsible disclosure all malicious skills were removed and 91.6% of hardcoded cases remediated.

Use these numbers as motivation for the gate, not as a score for any specific skill you are vetting.