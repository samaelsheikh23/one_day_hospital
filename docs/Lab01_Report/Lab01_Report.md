# Lab 01 Report: Branch Protection, Pull Requests & Merge Conflict

**Course:** Software Engineering – Practical Lab 01  
**Project Name:** One Day Hospital  
**Project Type:** Hospital Appointment Booking System  
**Project Status:** In Progress

---

## 1. Introduction

This report documents the team's GitHub collaboration activities for Lab 01. The team configured a branch protection rule for the `main` branch, created pull requests for team contributions, and created and resolved a merge conflict in `README.md`.

## 2. Branch Protection

A branch protection rule was configured for the `main` branch with the following settings:

- **Branch name pattern:** `main`
- **Require a pull request before merging:** Enabled
- **Require approvals:** Enabled
- **Required number of approvals:** 1

These settings are intended to ensure that changes are reviewed before they are merged into `main`, rather than being committed directly to the main branch.

> The original screenshot records a warning from the private repository. The public repository now requires one approving review for changes to [main](https://github.com/samaelsheikh23/one_day_hospital/branches). The rule applies to administrators too.

### Screenshot 1: Branch Protection Rule

![Branch protection rule](lab01_screenshots/branch-protection.png)

## 3. Pull Requests by Team Members

Every team member contributed through pull requests rather than relying on one person to submit all changes. The GitHub Pull Requests page shows six closed pull requests, all marked as merged:

| PR | Title | Author | Result |
|---|---|---|---|
| #1 | modified TEAM.md file | samaelsheikh23 | Merged |
| #2 | modified TEAM.md | Sawan37 | Merged |
| #3 | Modified TEAM.md | Sawan37 | Merged |
| #4 | modified README.md | Sawan37 | Merged |
| #5 | Modified README.md | samaelsheikh23 | Merged |
| #6 | modified README File | menna-abdelkreem | Merged |

The six merged pull requests document contributions from the three team members. The original merges predate enforcement of the current review rule.

### Screenshot 2: All Pull Requests

![All pull requests](lab01_screenshots/all-pull-requests.png)

## 4. Merge Conflict: How It Was Created

A merge conflict was created in `README.md` when two branches changed the same project-status line differently:

- **Current change on `ahmed`:** `Project Status: Almost complete`
- **Incoming change from `main`:** `Project Status: Under testing`

Because the two branches modified the same line with different values, GitHub could not choose the correct version automatically and reported a conflict in `README.md`.

### Screenshot 3: Conflicting README Content

![Conflicting README content](lab01_screenshots/conflicting-readme-content.png)

### Screenshot 4: GitHub Detected the Conflict

![Merge conflict detected](lab01_screenshots/merge-conflict-detected.png)

## 5. How the Conflict Was Resolved

1. GitHub showed that the pull request had conflicts in `README.md` and prevented merging until the conflict was resolved.
2. The team opened GitHub's conflict-resolution editor.
3. The two versions of the project-status line were reviewed and the intended final content was selected.
4. The conflict markers (`<<<<<<<`, `=======`, and `>>>>>>>`) were removed from the resolved file.
5. The file was marked as resolved and the merge-resolution commit was committed.
6. The pull request was successfully merged and closed.

### Screenshot 5: Conflict Resolution Editor

![Conflict resolution editor](lab01_screenshots/conflict-resolution-editor.png)

### Screenshot 6: Pull Request Successfully Merged

![Pull request successfully merged](lab01_screenshots/pull-request-merged.png)

The screenshots show the file marked as resolved and GitHub's confirmation: **“Pull request successfully merged and closed.”**
