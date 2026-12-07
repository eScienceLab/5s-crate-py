---
name: Pull Request
about: For submitting a code change.
---

<!--
Hi there!

Thanks for helping to contribute to this repository.
Your contribution is very much appreciated.
-->

<!--
Here's a few things to think about when writing a PR; feel free to edit things around.
-->

## Issue Description

<!-- These are things to put in the main description of the PR. Also pick a pithy title! -->

### What Issue does this PR fix?
Is this fixing an issue? If so, please `#ref` its ID. This helps a lot!
<!-- An issue is not required for submitting a PR, but it is strongly encouraged for all but the most trivial of fixes (like a spelling mistake in the README). -->

For extra magic, write that reference as this sentence: `This fixes #ref.` or this `Closes #ref.`
This causes the PR to _automatically_ close the referenced issue when merged.

### What does this PR do?
What do you think this PR does? We can see what it _actually_ does by reading the code,
but it's very helpful to have a short description of what you _intend_ it to do.

### Is this PR an appropriate size.
To help reviewers it is sensible to make the PR as focused and atomic as possible. If you have created several feature changes which depend on each other please consider creating a [PR stack](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-stacked-pull-requests) instead of one single large PR.
<!-- If you know it's going to take quite a bit more work before it is ready for review, consider making this a Draft PR instead, via the dropdown on the Submit button. -->

## Standard Review Checklist for _Authors_
<!-- These do not all apply to every PR, and some are easy YESes. You don't have to get everything on the list ticked off, but it's a very good starting point for a top-quality feature change. -->
<!-- If you can change these checklist items to be something checked automatically instead of manually, so much the better. If you've got that working, you might be able to remove them from the checklist and make them Required workflow checks instead. -->
- [ ] Does the code change do what it is claimed to do? <!-- Keeping PRs small makes this easier. -->
- [ ] Is the code change able to be built? <!-- Whatever that means for the particular case. -->
- [ ] Is the code change tested? <!-- Testing is a complex topic... -->
- [ ] Is the code change documented? <!-- Particularly important for API changes. -->
- [ ] Does the code change follow the repository's style guide, if there is one? <!-- Internal consistency aids readability and reviewability. -->
<!-- Adding more items to this checklist is fine, but it adds friction for both developing and reviewing. -->
