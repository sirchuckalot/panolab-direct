# Install PanoLab

One command installs PanoLab on a Linux laptop. PanoLab gets its own Docker, which runs as your
user without administrator rights. Software in its containers, AI agents included, never runs as
the laptop's administrator. A Docker that is already on the laptop, with its containers and
images, stays as it is.

Tested on Ubuntu 20.04.

## What you need

- 64-bit Intel or AMD Linux with systemd, and 60 GB free
- `docker`, `git`, `python3` (3.8 or newer) and `curl`. Docker 23 and newer also needs `buildx`.
- `Xilinx_ISE_DS_Lin_14.7_1015_1.tar`, the ISE 14.7 installer for Linux from Xilinx. Leave it packed.
- `Xilinx.lic`, your own node-locked ISE license
- `ise-system-edition.batch`, the unattended install settings. PanoLab uses its own copy if you leave it out.

## 1. Get PanoLab and put the files in place

    git clone -b pmc https://github.com/sirchuckalot/panolab-direct.git ~/panolab-direct
    cd ~/panolab-direct

If you have the files as one bundle, `panolab-files.tar`, in Downloads:

    mkdir -p ~/panolab-files
    tar -xf ~/Downloads/panolab-files.tar -C ~/panolab-files

Otherwise copy them into `~/panolab-files` yourself. They stay outside the repo.

## 2. Prepare the laptop, once

Docker needs a few small extra programs to run without administrator rights. They differ per
Linux, so this step is separate, and the installer is the same everywhere.

**Ubuntu 20.04**

    sudo bash host/prepare/ubuntu-20.04.sh

It installs the packages `uidmap` and `slirp4netns`. Ubuntu 20.04 has no package for the other
two parts, so it downloads RootlessKit and Docker's start script and checks them.

**Another Linux.** Nobody has tried one yet. The installer needs these commands, whatever the
packages are called: `dockerd`, `containerd`, `iptables`, `newuidmap`, `newgidmap`, `slirp4netns`,
`rootlesskit` and `dockerd-rootless.sh`. Docker's own packages have the last two in
`docker-ce-rootless-extras`. Your user needs a range in `/etc/subuid` and `/etc/subgid`. The
installer tries all this out before it changes anything, and names what is missing. A step that
works belongs in `host/prepare/`, as one more file.

Ubuntu 24.04 also stops ordinary users from running containers, unless a program has permission.
Its own `rootlesskit` package comes with that permission. A copy in `/usr/local/bin` does not.

## 3. Install

    bash panolab-install.sh

For another folder with files, use `bash panolab-install.sh --files DIR`. The installer asks for
your password once. The rest runs on its own for a long time. You can close the window, and the
same command shows the progress again.

The setup accepts Xilinx's license screens for you, so running it means you agree to those terms.

It worked when the last line starts with `PANOLAB INSTALL OK`. Just above it is a table that
compares a PMC test build with the known good one. Timing errors must be 0. The test build shows
that the tools work. Its network address and board ID are made up, so never load it on a board.

## If it stops

Copy the block between the two dashed lines and send it. After a fix, run the same command
again. Finished parts are kept. The full log is `~/panolab-install/install.log`. The packages in
each container are listed in `~/panolab-install/packages-*.txt`.

## Look at the containers

The plain `docker` command shows the laptop's own Docker. For PanoLab's:

    docker -H unix:///run/user/$(id -u)/docker.sock ps

The containers have no limit on memory, processors or number of processes. ISE and the AI agents
may use the whole laptop.

## Uninstall

    bash panolab-install.sh uninstall

This removes PanoLab's Docker with everything in it, ISE, all ISE builds and the tunnel service.
The laptop's own Docker, `~/panolab-files` and this folder stay. The programs from step 2 stay
too. To take those away afterwards:

    sudo bash host/prepare/ubuntu-20.04.sh remove

## What decides what

- `docker/`: the recipes. They say what is in each container.
- `host/compose.*.yaml`, `docker/compose.setup*.yaml`: how the containers run. After a change, run
  `host/render-recipes.sh`. It needs Docker Compose. Installing does not.
- `host/install-containers.py` also holds the fingerprint of the 203 packages around ISE. If a build
  differs, the install stops.
- `panolab-install.sh` follows these files and refuses to run with uncommitted changes to them.

## Later: connect ChatGPT

    bash panolab-install.sh connect

This asks for a tunnel ID and a runtime API key, and turns the tunnel on.
