# Chapter 07: Local LLM Agents for fun #

## Maybe start with my rant mode first ##

I have many private repos actually ~~work life balance~~.

If you followed most chapters in top level, just for an "user story", you can feel that I won't abaondon this repo this soon.

However if I still pour "AI related contents in board sense" or even "oh wait it is not even about image generation, or art" into this repo, it can't form its own storyline.

Therefore:

- [ITAI build (as a rare ARM Desktop, Windows On ARM later)](../ch04/itai.md) has split into seperated repo already.

- Vibed codes are kept with only the "most artistic one" with multiple programming language. Somehow they influenced the execution plan in my day job, and got discarded almost insantly. They solved specific problems very well, but yeah, business can *deny* such specific problem instead of apply the solution.
  - They are still in `ch97` which they are random enough to not split into seperated repo.
  - But I do think there won't be more, unless they get discarded from my day job.

And then somehow I just gain so many deployment skills after the "vibe code" trend, maybe it is being influenced by the market (I still do code, but will compare if it really worths for my code structure / archieture / insight).

Right now there are **coincidences**, or "signals", which I didn't plan, or gamble for:

- My 4x V100 build in [ch04](../ch04/4xV100_v4.md) can host a moderate size multimodal agentic LLM with many abilities. [revolta](./revolta) will store my deployment details based from [Leonccaa/ReVolta](https://github.com/Leonccaa/ReVolta), the dedicated solution for 4x V100, hosting a whopping 125B [Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next) with optimizations. It is also *alibrated* which is able to withstand the minor contents in this topic (I see it as against censorship).
  - It is possible with my experience in vllm-sr in [ch97](../ch97/vllm-sr/) which get familiar with VLLM and docker quickly.

- Outside this repo, I have used [hermes desktop](https://hermesagent.com/desktop) quite a while (picked by my seniors, I prefer CodeX with GPT for work, it never stable and risky to deliver to customers with public commitment a.k.a promises).
  - hermes-vllm-qwen combo is *reckless*. In a particular moment it just [can't function](https://github.com/NousResearch/hermes-agent/issues/136486), and the same org published a [self developed model](https://huggingface.co/NousResearch/Arete-27B/discussions/37) which there are no demos at all.
  - Now I have vibed a [shell script](./hermes-desktop) to "select" the version to install. It is still have no guidelines / announcements to let user pin in a "stable / known good" version.
  - The `SOUL.MD` is good enough to let LLM less influenced by User, which is essential for my exploration here.

- A1111, or any gradio based application, or ComfyUI, has its own API to let agent interact. It is already available almost since day one. MCP / skills can be easily vibed or searched.

- Poitical issue also:
  - I started [ch06](../ch06/) mainly because HuggingFace putting a global storage limit, fearing of disappearing of most open training dataset (then I actually trained it)
  - Now the [TRACE act](https://www.thetechbag.com/blog/trace-act-hugging-face-github-foreign-ai-model-downloads) may for HuggingFace to perform KYC or log downloads of the open weight models. HF is heavily depended from VLLM, yet VLLM is one of the major inference engine, which I should act fast to have my own local LLM instead of months later. *I don't see other international public CDN yet.*

Since the **ingredients of a full local agent** is fufilled, I can have some automated works to keep image generation never stop and having more fun on it. I will keep the vibed content at reasonable level, so expect neuralese and sometimes tone change.

## Limitation of LLMs to remind me where the fun stops ##

- [Even multimodal LLMs can see, they don't see that well.](./chats/26122001.md) Human remains to be the audiance.
