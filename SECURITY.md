# Security policy

## Supported versions

Only the latest release gets security fixes. There are no fixes for older versions: update first, then check whether the
problem is still there.

## Report a vulnerability

**Don't open a public issue, pull request or discussion for a security problem.**

Report it privately: open the [Security tab](https://github.com/bsmarcelo/blueslate/security) and choose
**Report a vulnerability**. Only the maintainer and the people you add can read it.

Please include:

- the Blueslate version, from Tools > Addon Manager or `package.xml`
- the FreeCAD version and the operating system, from Help > About FreeCAD > Copy to clipboard
- what an attacker could do, and what they need for it, such as a prepared file
- the steps to reproduce it, with the smallest file that shows it
- a fix, if you have one in mind

Remove private data from files and logs first. You may write in English or Portuguese.

## What happens next

Blueslate has one maintainer, who works on it in spare time. These are goals, not guarantees:

1. You get a first answer within 7 days.
2. You hear whether the problem is confirmed, and how serious it is, within 14 days.
3. A confirmed problem is fixed in a new release. The advisory is published with it, and names you if you want.

Please keep the details private until the fix is released. If 90 days pass without one, you are free to publish.

## What counts

Blueslate is Python code that runs inside FreeCAD with your user's permissions. FreeCAD doesn't isolate add-ons.

Blueslate's own code makes no network connections, collects no data and starts no other programs. It stores its settings
in FreeCAD's user parameters. It changes documents only through actions that you take. Anything that breaks one of these
statements is a security problem.

Report here, for example:

- a document, label or file name that makes Blueslate run code or commands
- a release file that differs from what its tag builds
- a weakness in the build or release workflows

Report elsewhere:

- **FreeCAD itself**, including files that run code without Blueslate: see
  [FreeCAD's security page](https://github.com/FreeCAD/FreeCAD/security).
- **Crashes, lost work and wrong results** that an attacker couldn't use: open a normal
  [issue](https://github.com/bsmarcelo/blueslate/issues).

## Stay safe

- Download Blueslate only from its [Releases page](https://github.com/bsmarcelo/blueslate/releases) or through FreeCAD's
  Addon Manager.
- Be careful with FreeCAD files from people you don't know, with or without Blueslate.
