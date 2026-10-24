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

**Important note:** GitHub displayed a warning that the rule would not be enforced on this private repository unless it was moved to a GitHub Team or Enterprise organization account. Therefore, the screenshot shows that the rule was configured, but enforcement was not guaranteed under the repository's current account/plan.

<img width="1215" height="733" alt="branch protection" src="https://github.com/user-attachments/assets/37683281-c591-4d1f-ab13-f4c99ff9c505" />


## 3. Pull Requests by Team Members

Every team member contributed through a pull request rather than relying on one person to submit all changes. The GitHub Pull Requests page shows six closed pull requests, all marked as merged:

| PR | Title | Author | Result |
|---|---|---|---|
| #1 | modified TEAM.md file | samaelsheikh23 | Merged |
| #2 | modified TEAM.md | Sawan37 | Merged |
| #3 | Modified TEAM.md | Sawan37 | Merged |
| #4 | modified README.md | Sawan37 | Merged |
| #5 | Modified README.md | samaelsheikh23 | Merged |
| #6 | modified README File | menna-abdelkreem | Merged |

The screenshot confirms that the repository has six closed pull requests and that each listed pull request was merged. It also shows contributions from three different authors. The table records the visible PRs; the team should confirm that every member has at least one merged PR if the instructor expects one per member.

## 4. Merge Conflict: How It Was Created

A merge conflict was created in `README.md` when two branches changed the same project-status line differently:

- **Current change on `ahmed`:** `Project Status: Almost complete`
- **Incoming change from `main`:** `Project Status: Under testing`

Because the two branches modified the same line with different values, GitHub could not choose the correct version automatically and reported a conflict in `README.md`.

## 5. How the Conflict Was Resolved

1. GitHub showed that the pull request had conflicts in `README.md` and prevented merging until the conflict was resolved.
2. The team opened GitHub's conflict-resolution editor.
3. The two versions of the project-status line were reviewed and the intended final content was selected.
4. The conflict markers (`<<<<<<<`, `=======`, and `>>>>>>>`) were removed from the resolved file.
5. The file was marked as resolved and the merge-resolution commit was committed.
6. The pull request was successfully merged and closed.

The screenshots show the file marked as resolved and GitHub's confirmation: **“Pull request successfully merged and closed.”** The exact final status wording is not fully visible in the supplied screenshots, so this report does not assume which value was kept.

## 6. Evidence from Screenshots

- **Branch protection screenshot:** Shows the `main` rule, pull-request requirement, one required approval, and GitHub's warning about enforcement on the private repository.
- **Conflict detected screenshot:** Shows the merge conflict in `README.md` and the disabled merge action before resolution.
- **Conflict editor screenshot:** Shows `README.md` marked as resolved and the option to commit the merge resolution.
- **Successful merge screenshot:** Shows that the pull request was successfully merged and closed.
- **Pull requests overview screenshot:** Shows six closed pull requests (#1–#6), all merged, with contributions from `samaelsheikh23`, `Sawan37`, and `menna-abdelkreem`.

## 7. Conclusion

The team practiced collaborative development using GitHub by configuring a branch protection rule, submitting changes through pull requests, and resolving a merge conflict in `README.md`. The Pull Requests page shows six merged pull requests from team members. These practices improve collaboration and make project changes easier to review and trace. The branch-protection enforcement warning should be addressed if the lab requires the rule to be actively enforced on the private repository.

## Appendix: Suggested Note for README.md

During Lab 01, the team created and merged pull requests for changes to `TEAM.md` and `README.md`. A merge conflict occurred in `README.md` because the `ahmed` and `main` branches changed the project-status line differently. We resolved the conflict in GitHub's conflict-resolution editor by reviewing both versions, selecting the intended final content, and removing the conflict markers. After committing the resolution, the pull request was successfully merged into `main`.
