# phantom

> Every git repository contains a second history nobody renders: the work that was *almost* built. Phantom renders it.

`git log` shows you what survived. It does not show what you tried, abandoned, branched off, force-pushed away, reverted, or rewrote so many times the file became a graveyard. That history is sitting inside every `.git` directory on earth — in the reflog, in dangling objects, in revert chains, in churn patterns — and almost no tool reads it.

`phantom` reads it. One command, one self-contained HTML file, fully local, no cloud, no AI runtime, no remote calls. MIT.

```
pip install -r requirements.txt
python -m phantom <path-to-any-git-repo>
```

That's it. Open `phantom-report.html`.

## What you see

| | What it captures | What it tells you |
|---|---|---|
| **ghost commits** | commits in the reflog (or dangling) that no branch or tag points to anymore | the work that almost happened — abandoned experiments, deleted branches, rewritten history |
| **reverts** | explicit `git revert` chains, with the original subject they undid | decisions the project changed its mind about |
| **churn** | files rewritten the most | where the project still doubts itself |
| **bedrock** | files quiet the longest | what the project has stopped questioning |

These four signals already exist in any non-trivial repository. They are simply never collected and rendered together.

## Why this didn't exist already

It did, in pieces. `git reflog` exists. `git fsck --lost-found` exists. People know they exist. Nobody renders them as a *first-class view of the project's negative space*, alongside the lived history. The reflog is the most underused dataset in version control.

The point of phantom is not "look at this clever tool." The point is: every project you have ever read on GitHub had a phantom underneath it that you never got to see. Now you can.

## Universal

`phantom` works on any git repository — code, prose, design files, music projects under git, datasets, anything you version. The negative space of a novel-in-progress is as real as the negative space of a kernel.

## Install

Requires Python 3.10+ and `git` on your `PATH`.

```
git clone https://github.com/dev-sudeep018/phantom
cd phantom
pip install -r requirements.txt
python -m phantom .
```

Or install as a CLI:

```
pip install .
phantom /path/to/repo
phantom /path/to/repo --open       # open report in browser
phantom /path/to/repo --no-html    # terminal output only
```

## Examples

### 1. Run on phantom itself

```
python -m phantom .
```

The first run on a fresh repository is itself instructive — almost no negative space, almost no ghosts. Watch what happens after a week of real work.

### 2. Run on any repo you have lying around

```
python -m phantom ~/code/some-old-project
```

The older the project, the louder the phantom. You will probably find ghost commits from years ago you no longer remember writing — branches you deleted but git still remembers, force-pushes that left orphans, experiments you did at 2am.

For more, see [`examples/`](./examples).

## What phantom is not

- not an AI tool. There is no model, no inference, no API. It reads `git` and renders HTML.
- not a productivity dashboard, code reviewer, or linter.
- not a cloud service. Nothing leaves your machine.
- not a behavior change. It reads what `git` already records.

## How it works (short version)

1. `git rev-list --all` → set of *reachable* commits (the lived history).
2. `git log -g --all` and `git fsck --lost-found` → set of *known* commits (everything git remembers).
3. The set difference is the ghost layer.
4. Reverts are pulled by grep on commit messages, with the original subject resolved.
5. Churn and bedrock come from a single `git log --all --name-only` scan, joined against the current working tree.
6. Everything is rendered into one self-contained HTML file (no external assets, opens offline).

Total dependencies: `jinja2`. That is the entire surface area.

## Status

`v0.1.0` — first cut. The signals above are real and useful on day one. Future releases will add: branch-graph SVG with ghosts as dashed forks, line-level "added then removed within N commits" detection, and an interactive timeline. Issues and PRs welcome.

## License

MIT — see [LICENSE](./LICENSE).
