# VS Code is connected to your JupyterHub job

This window is connected to the compute node in your JupyterHub job.

To open a workspace, use
1. **File > Open Folder**, or
2. `code ~/myproj` on the command line.

Please open a sub-directory of your home as a workspace, like `~/myproj`,
rather than `~` itself or any directory on Ceph. This helps reduce load
on the shared filesystems, as VS Code crawls the entire directory tree
of the workspace.
