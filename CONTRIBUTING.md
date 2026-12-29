# How we work

Changes land through a branch and a pull request. Merging does not create AWS resources.

`make check` and `make pipeline` are the local checks. On Windows use `mingw32-make` and `PYTHON="py -3.10"`.

Do not commit access keys. Do not apply Terraform from CI except the manual workflow on `main` with confirm `apply-dev-maritime-lake`. Do not land files except the manual workflow on `main` with confirm `land-dev-maritime`.
