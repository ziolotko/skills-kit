# When a build doesn't pass

1. **Read the first error**, not the last: the later ones often follow from it.
2. **Where does it fail?** The first line of the run says what was checked.
   - **Committed code fails, the working folder builds**: something isn't committed. Look at `git status` here and in the repositories `beside`, and for files git ignores.
   - **Both fail**: the change broke it. Find what the error names, and who else uses it.
   - **Nothing in the code explains it**: the machine. No space on the disk, a missing SDK or simulator, a library that can't be downloaded. Say so; it says nothing about the code.
3. **An error that makes no sense** may come from old build files. They are in `~/.cache/skills-kit/verify`, and can be deleted at any time; then the next build takes longer. Do it once, and say that you did.
