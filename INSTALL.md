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

## Later: connect ChatGPT, Codex and GitHub

Do this after the install, in this order. GitHub is only for people who push changes.

You use two windows: a **browser**, and a **terminal** on the PanoLab laptop. Paste in the
terminal with Ctrl+Shift+V. Never paste a key or token in a chat or a file in this repo.

Use one name everywhere, so you can tell your laptops apart. This guide writes
`panolab-my-laptop`. Put your model in place of `my-laptop`.

| You copy | It looks like | You get it from | You paste it |
| --- | --- | --- | --- |
| Tunnel ID | `tunnel_` and 32 small letters and digits | step 1 | terminal, step 3 |
| API key | starts with `sk-`, long | step 2, shown once | password manager, then terminal, step 3 |
| One-time code | two short groups, like `ABCD-12345` | terminal, step 5 | browser, step 5 |
| GitHub token | starts with `github_pat_`, long | step 6, shown once | password manager, then terminal, step 6 |

Before you start: through ChatGPT, the access and development containers can reach the internet
and your home network. They cannot reach services that listen only on the laptop itself.

### Step 1. Browser: create the tunnel

Open https://platform.openai.com/settings/organization/tunnels and click **Create tunnel**. Every
laptop needs its own. Never use one tunnel on two laptops.

| Field | What to put in it |
| --- | --- |
| Name | `panolab-my-laptop` |
| Description | `Connects ChatGPT to PanoLab on my laptop. Delete it if the laptop is lost or retired.` |
| Organizations | Leave it. Your own organization is already selected. |
| ChatGPT workspaces | Click the box and pick the workspace you use in ChatGPT. If you leave it empty, ChatGPT does not list the tunnel in step 4. |
| Restrict client network access | Leave it unticked. |

Click **Create**. The page now lists your tunnel. Its row shows the name, then the ID, which is cut
off on the screen. You copy the ID in step 3, from this page.

### Step 2. Browser: create the key

Open https://platform.openai.com/settings/organization/api-keys and click **Create new secret key**.

| Field | What to put in it |
| --- | --- |
| Owned by | **You** |
| Name | `panolab-my-laptop` |
| Project | **Default project** |
| Expiration | This opens after you pick the project. Choose the one that never expires. When a key expires, the connection stops. |
| Permissions | **Restricted**. In the list that opens, give **Tunnels** both **Read** and **Use**. Leave every other line at **None**. |

Click **Create secret key**. A window shows the whole key, once. In this order:

1. Click **Copy**.
2. Paste it into your password manager and save it as `panolab-my-laptop`.
3. Only then click **Done**.

The API keys page then lists your key. Nothing there is useful for the next step: `key_...` is only
a tracking number, and the `sk-...` is shortened. If you did not save the whole key, delete it and
make a new one.

### Step 3. Terminal: turn the tunnel on

Have both ready first: the Tunnels page from step 1 open in the browser, and the key in your
password manager. Then, in the terminal:

    cd ~/panolab-direct
    bash panolab-install.sh connect

| The terminal shows | What to do |
| --- | --- |
| `Tunnel ID (starts with tunnel_):` | On the Tunnels page, find the row `panolab-my-laptop`. Click the two small squares right of its ID. That copies the whole ID. Paste it in the terminal and press Enter. |
| `API key (starts with sk-, nothing shows while you paste):` | Copy the key from your password manager. Paste it in the terminal and press Enter. The screen stays blank. |
| `[sudo] password for ...:` | Type your laptop password and press Enter. It does not always ask. |

Wait up to 90 seconds. It worked when the last line is:

    TUNNEL OK: OpenAI accepted this laptop.

If it starts with `STOP`, run the same command again and paste both again. The tunnel comes back by
itself after a restart.

### Step 4. Browser: add PanoLab to ChatGPT

Open https://chatgpt.com/plugins, click the **+** button, then **Add custom MCP server**.

| Field | What to put in it |
| --- | --- |
| Icon (optional) | Skip it. |
| Name | `panolab-my-laptop` |
| Description (optional) | `PanoLab on my laptop: access, development and ISE 14.7 containers` |
| Connection | Click **Tunnel** instead of **Server URL**. Then pick `panolab-my-laptop`. If ChatGPT asks for an ID, paste the tunnel ID. |
| Authentication | Change **OAuth** to **No authentication**. PanoLab has no sign-in page. The tunnel decides who gets in. |
| Advanced OAuth settings | Skip it. |
| I understand and want to continue | Tick it. ChatGPT can then use PanoLab's tools, which can change files and start builds. |

Click **Create as a plugin**. A box appears with the button **Connect panolab-my-laptop**. Click
that button. Without it the plugin is not in the chat menu.

Now try it. This works inside a ChatGPT project too:

1. Open your project. If it was already open, reload the page. The box near the top says
   **New chat in** and the project's name. Without a project, click **New chat**.
2. Click the **+** at the left of that box, and pick `panolab-my-laptop`. Its name appears in blue
   at the start of the box. Do this in every new chat.
3. Behind the blue name, paste this and send it:

       Run lab_status and repo_status, and change nothing. Tell me the branch, whether there are
       uncommitted changes, and the state of each container.

4. If ChatGPT asks for permission to use a tool, allow it.

It worked when the answer names the branch `pmc` and three available containers.

### Step 5. Terminal and browser: sign Codex in

Codex runs only in the development container, and uses your ChatGPT account.

    bash panolab-install.sh codex

1. The terminal shows a web address, `https://auth.openai.com/codex/device`, and a one-time code that
   works for 15 minutes. Leave the terminal open. It waits for you.
2. Open the address in the browser. Sign in with the ChatGPT account from step 4 if it asks.
3. Type the code from the terminal and approve.
4. Go back to the terminal. It goes on by itself.

Two warnings about `PATH aliases` and `/tmp` are harmless. It worked when the last line is:

    CODEX OK: signed in and saved.

If Codex asks you to sign in again some day, run the same command again. Do not copy a sign-in
from another laptop.

### Step 6. Browser and terminal: GitHub, only if you push changes

The account must own the repository this folder was cloned from. Open
https://github.com/settings/personal-access-tokens/new

| Field | What to put in it |
| --- | --- |
| Token name | `panolab-my-laptop` |
| Description | `Pushes PanoLab changes from my laptop. Delete it if the laptop is lost or retired.` |
| Resource owner | The account that owns the repository |
| Expiration | **No expiration**, or **Custom** and a date. After that date you need a new token. |
| Repository access | **Only select repositories**, then pick `panolab-direct` |
| Permissions | Choose **Repositories**, **Add permissions**, tick **Contents**, and change it to **Read and write**. GitHub adds "Metadata: Read-only" itself. |

Click **Generate token**. Copy it now and save it in your password manager. It is shown only
once. Then, in the terminal:

    bash panolab-install.sh github

Paste the token and press Enter. The screen stays blank. It worked when the last line is:

    GITHUB OK: git push works from this folder.

This only checks the token. It pushes nothing. The AI agents cannot see the token.

### Where these are kept, and how to undo them

| What | Where on the laptop | To end it |
| --- | --- | --- |
| Tunnel ID and key | `/etc/panolab-tunnel`, for the administrator and the tunnel's own account | Delete both on the OpenAI pages, and the plugin in ChatGPT |
| Codex sign-in | `~/.config/panolab/codex-auth` | `uninstall` removes it |
| GitHub token | `~/.config/panolab-github`. `uninstall` leaves it. | Delete it on GitHub, then delete that folder |

To only pause ChatGPT: `sudo systemctl disable --now panolab-tunnel`. To resume, run `connect` again.

## Later: use your own Pano G2

For a Pano Logic G2, Rev B, with a Xilinx USB cable (Platform Cable USB II) on its JTAG pins. Every
command here runs in the terminal of the PanoLab laptop, from `~/panolab-direct`. None of them
writes the board's flash, so switching the Pano off and on always brings back the design in it.
Let nothing else use the board meanwhile, ChatGPT included.

| Command | What it does | It worked when the terminal shows |
| --- | --- | --- |
| `python3 host/board.py check` | Asks the board if it is there | `BOARD OK` |
| `python3 host/board.py copy` | Saves a copy of the whole flash. About 15 minutes. | `FLASH COPY OK` and `The board runs its own design again.` |
| `python3 host/board.py identity` | Asks for the network address (MAC) and the serial number on the Pano's label | `BOARD STORED` |
| `python3 host/board.py build` | Compiles the PMC for that board. About 10 minutes. | `BOARD BUILD OK` |
| `python3 host/board.py load` | Runs that PMC from the FPGA's memory and asks it who it is over the network | `BOARD LOAD OK` |

During `copy` the board does nothing else: a helper design takes the place of the running one, so
there is no network and no picture. The command reads everything twice, compares, and starts the
board's own design again. If it says that did not work, switch the Pano off and on.

For `load`, connect the Pano to the same network as the laptop. The network must give out addresses
(DHCP), as home routers do.

The flash copy and the label's values are kept in `~/panolab-private`. The containers cannot see
that folder, and `uninstall` leaves it. The build needs the values too, so `build/board` holds them
as well, and the AI agents can read that. Neither folder goes to GitHub.
