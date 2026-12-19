# Setting up ReVolta and some background GPU findings #

## Basic Docker install ##

On Arch Linux, the recommended way to install and use Docker is to install Docker Engine directly from the official package repository. For detailed configuration, refer to the [ArchWiki Docker guide](https://wiki.archlinux.org/title/Docker).

Installing and starting Docker Engine

1. Install the packages (if you need builds or Compose, install `docker-buildx` and `docker-compose` as well):
2. Start the service and enable it on boot:
3. Run commands without sudo (takes effect after re-logging in or running `newgrp docker`):

```bash
sudo pacman -Syu docker docker-buildx docker-compose nvidia-container-toolkit
sudo systemctl enable --now docker.service
sudo usermod -aG docker $USER
```

## Burn test ##

```sh
# latest is currently 11.8 also
docker pull oguzpastirmaci/gpu-burn:cuda11.8.0
# 90% VRAM 30s
docker run --gpus all --rm oguzpastirmaci/gpu-burn:cuda11.8.0 -tc -m 90% 30
```

## ReVolta ##

- Run `set_env.sh`.

```sh
docker pull ghcr.io/leonccaa/revolta:0.3.1
cd /home/user/docker-app/revolta
docker run --rm --entrypoint python3 -e HF_TOKEN=«redacted:hf_…» -v /run/media/user/WD_SN810/data/revolta:/data/revolta -v "$PWD":/vllm-workspace ghcr.io/leonccaa/revolta:0.3.1 make_model.py
sh start.sh
```

## NVLink ##

The most direct way is to run `nvidia-smi nvlink --status` (or the short form `-s`) in a terminal to check the active status and bandwidth of each NVLink. For a complete troubleshooting workflow, see the NVLink diagnostics and hands-on guide.

Commonly used check commands

- Connection status and speed: `nvidia-smi nvlink --status` (add `-i <GPU_ID>` to target a single GPU)
- GPU topology matrix: `nvidia-smi topo -m` (confirm whether GPUs are interconnected via NVLink or have fallen back to PCIe)
- Feature support: `nvidia-smi nvlink --capabilities` (check capabilities such as P2P and atomics)
- Error counters: `nvidia-smi nvlink --errorcounters` (view CRC, Replay, and Recovery errors; for more usage, cross-reference the NVIDIA NVLink command documentation)
- Actual throughput: `nvidia-smi nvlink --getthroughput d` (view tx/rx data volume in KiB)

```sh
lspci | grep NVIDIA
nvidia-smi topo -m
nvidia-smi topo -p2p r
nvidia-smi nvlink --status
```

- If the matrix shows only PIX, PHB, or SYS instead of NV1/NV2, NVLink is not active on the host.

```log
$ nvidia-smi topo -m
	GPU0	GPU1	GPU2	GPU3	CPU Affinity	NUMA Affinity	GPU NUMA ID
GPU0	 X 	SYS	SYS	SYS	12-15	3		N/A
GPU1	SYS	 X 	SYS	SYS	8-11	2		N/A
GPU2	SYS	SYS	 X 	SYS	4-7	1		N/A
GPU3	SYS	SYS	SYS	 X 	0-3	0		N/A

Legend:

  X    = Self
  SYS  = Connection traversing PCIe as well as the SMP interconnect between NUMA nodes (e.g., QPI/UPI)
  NODE = Connection traversing PCIe as well as the interconnect between PCIe Host Bridges within a NUMA node
  PHB  = Connection traversing PCIe as well as a PCIe Host Bridge (typically the CPU)
  PXB  = Connection traversing multiple PCIe bridges (without traversing the PCIe Host Bridge)
  PIX  = Connection traversing at most a single PCIe bridge
  NV#  = Connection traversing a bonded set of # NVLinks

$ nvidia-smi nvlink --status
GPU 0: Tesla V100-SXM2-32GB (UUID: GPU-79ea7b79-fad3-855e-728c-462015cb8146)
NVML: Unable to retrieve NVLink information as all links are inActive
GPU 1: Tesla V100-SXM2-32GB (UUID: GPU-693a095c-b0fa-d791-a2e8-9783d73be291)
NVML: Unable to retrieve NVLink information as all links are inActive
GPU 2: Tesla V100-SXM2-32GB (UUID: GPU-b01ee7c3-49c9-de3e-4d36-d67cd6a5d4d9)
NVML: Unable to retrieve NVLink information as all links are inActive
GPU 3: Tesla V100-SXM2-32GB (UUID: GPU-fff9f455-88ec-ef86-701c-7bbb612a28c5)
NVML: Unable to retrieve NVLink information as all links are inActive
```
