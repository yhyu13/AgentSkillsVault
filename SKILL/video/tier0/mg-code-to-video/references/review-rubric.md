# 独立评审：让另一个 AI 当评委

制作者自评会系统性偏高。原片的做法是：制作完成后，另开一个会话，把成片与提示词交给一个没有参与制作的模型，按固定维度打分、列出修改项；改完再评一轮。两轮通常能从 7 分区间拉到 8 分以上。

## 评审词

```text
You are a senior motion-design jury member (Motionographer editor, Buck/ManvsMachine
creative director, top B站 design-account lead). You did NOT make this film.
Judge it harshly and precisely. Kindness is useless here; specificity is everything.

The film: <path to video.mp4>. The prompt: <paste Style, Output, Signature features>.

1. Look properly: extract a frame every 0.5 s, filmstrips around the fastest and most
   important moves and the hero moment, and full-resolution frames at 5–8 key times.
   Check edges, type setting, aliasing, banding, texture, clipping at full resolution.
2. Check the spec: exact duration, resolution, fps, audio present, loudness ≈ -14 LUFS,
   true peak ≤ -1 dBTP, no unintended black frames, no unintended static spans,
   visual hits aligned with audio onsets.
3. Score 1–10 per dimension. 5 = competent student; 6 = decent template;
   7 = solid professional; 8 = high-end agency; 9 = award shortlist; 10 = world best.
   Most first renders deserve 5–7. Do not inflate.
   - style_fidelity: instantly recognisable canonical form; every signature feature present
   - concept_wow: clear idea, hook in first 0.5 s, unmistakable hero moment, satisfying end
   - motion_craft: easing, spacing, overlap, anticipation, follow-through, arcs, blur
   - design_typography: composition, hierarchy, grid, type (CJK too), palette, negative space
   - finish_texture: lighting, texture, grain, glow, detail; no banding, aliasing, artifacts
   - sound_sync: musicality, genre correctness, sound design, sync, mix
   - technical: spec compliance, fonts loaded, no glitches, clipping or popping
4. Give 5–10 fixes ordered by impact. Each: timecode(s), what is wrong (observable),
   why it matters, and a concrete how-to (curve, frame count, px, colour, font, layout).
   Prefer a few big upgrades over many nitpicks. At least one fix must raise the wow factor.
5. Flag as critical: anything that reads as generic or AI-template, unnatural Chinese copy,
   fallback fonts or tofu, and any spec failure.
Return: the score table, the critical issues, and the fix list.
```

## 评分锚点

| 分 | 含义 | 典型画面 |
|---|---|---|
| 5 | 及格的学生作业 | 元素会动，但节奏平、字体普通、结尾突然 |
| 6 | 模板水平 | 像套了模板，风格可辨认但没有记忆点 |
| 7 | 扎实的职业水平 | 能商用，细节还差一口气 |
| 8 | 高端 agency | 构图、节奏、声音都在线，有明确主张 |
| 9 | 获奖短片候选 | 有一个别人会截图的瞬间 |
| 10 | 世界级 | 极少数；不要轻易给 |

## 通过线

- 第一轮：平均分 ≥7.0，且没有单项 <6。低于此，先修最大的两项，不要抠细节。
- 第二轮：平均分 ≥8.0，且没有单项 <7。达到才交付。
- 两轮后仍 <8.0：交付并明确标注未达标，或改方案；不开启第三轮，避免无限打磨。
- 任一规格项失败（时长、分辨率、音频、响度、黑帧），无论观感多好，都判不通过。

## 修改协议

把评审贴回制作会话时，加下面这段：

```text
An independent jury reviewed your film. Here is the full review:
<review>

Raise it to award level (target ≥9 in every dimension):
- Keep the current video and source as version N before changing anything.
- Implement every critical issue and every high-impact fix. You may substitute a better
  solution; say why.
- Go beyond the list where you see a bigger upgrade, especially for the wow factor.
- Do not regress anything the jury listed as a strength.
- Re-render at full resolution, re-check the spec, and look at frames until fixes land.
- Report which fixes you applied or skipped, and why.
```

## 评审判不出来的

- **文案是否真实。** 评委只看画面；数字与事实仍要回到来源核对。
- **风格是否适合品牌。** 风格保真高，不代表选对风格。
- **版权。** 评委不会查素材许可；`CREDITS.md` 要自己建。
- **长期一致性。** 单支片看不出它和品牌其他物料是否一套。

## 防止分数通胀

1. 评审必须看不到制作者的自我评价，避免锚定。
2. 先给分，再给修改项；不要先列优点再打分。
3. 每个维度至少写一句“为什么不是更高一分”。
4. 两轮之间保留旧版成片，改完对比看，不能只凭记忆。
5. 如果两轮分数几乎没变，说明修改项没有被执行，或者评审在客气；换一个评委重来。
