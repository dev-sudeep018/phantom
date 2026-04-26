# phantom examples

Each script here is a one-liner you can run yourself. Phantom does not bundle prerecorded data — the whole point is to point it at *your* git history. These examples just show common ways to invoke it.

## 1. Negative space of phantom itself

```bash
cd ..
python -m phantom .
```

Expected: a small report. A fresh repo has almost no phantom — that is itself the lesson. The ghost layer accumulates only from real, lived work.

After you have made a few branches, deleted one, force-pushed once, and reverted a commit, run it again. The report will be very different.

## 2. Negative space of an old project on your disk

```bash
python -m phantom ~/code/some-old-repo --open
```

`--open` opens the HTML report in your default browser the moment it is generated. The older the repo, the louder the phantom. Long-lived projects routinely accumulate dozens of orphaned commits from deleted branches and force-pushes that the maintainers had no idea were still recoverable.

## 3. Stress test — phantom on a large public repo you have cloned

```bash
git clone --depth 1 https://github.com/django/django /tmp/django
# do some local experimentation: branch, edit, delete branch, etc.
python -m phantom /tmp/django
```

A `--depth 1` clone has very little negative space because reflog history was not transferred. This demonstrates an important point: *the phantom layer is local*. It is the trace of *your* work on a repository, not anyone else's.

## 4. Terminal-only mode (no HTML)

```bash
python -m phantom . --no-html
```

Useful in CI or over SSH. Prints a compact summary to stdout.

## 5. Dump report to a custom path

```bash
python -m phantom . --output /tmp/phantom-of-myrepo.html --open
```
