# Neural-manifold report: mfc-visual-search-demo

- rows: 120; neurons: 12; sessions: 6

## Boundary

- 本数据集是人工合成演示，不是人类颅内单神经元记录，不能外推到患者、临床或任何真实人群。
- 置换检验只检验标签可交换性；即使显著也不证明因果或机制。
- 平均发放轴依赖本次会话纳入的条件集合；换条件或换会话后必须重算轴与所有几何量。
- PCA 为每个会话分别计算，池化嵌入只允许作为描述性可视化。

## Contrasts

| id | label | space | expected | observed | mean ratio | p | p_holm | direction_match | null_consistent | n_sessions | status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| mfc_target_compression | MFC 再注视目标：刺激间扩散度下降（目标压缩） | full | lt | -3.979243 | 0.6996 | 0.004988 | 0.034916 | True | n/a | 3 | ok |
| mfc_target_compression_orth | 目标压缩：正交子空间对照 | orth | lt | -3.979243 | 0.6996 | 0.004988 | 0.034916 | True | n/a | 3 | ok |
| mfc_target_compression_parallel | 目标压缩：平均发放轴对照（阴性） | parallel | ne | -0.0 | n/a | 1.0 | 1.0 | n/a | True | 3 | ok |
| mfc_distractor_expansion | MFC 目标首次注视后：干扰项扩散度上升（干扰扩张） | full | gt | 3.192821 | 1.405844 | 0.002494 | 0.029928 | True | n/a | 3 | ok |
| mfc_distractor_expansion_orth | 干扰扩张：正交子空间对照 | orth | gt | 3.192821 | 1.405844 | 0.002494 | 0.029928 | True | n/a | 3 | ok |
| mfc_distractor_expansion_parallel | 干扰扩张：平均发放轴对照（阴性） | parallel | ne | -0.0 | n/a | 1.0 | 1.0 | n/a | True | 3 | ok |
| mfc_fast_dispersion_full | MFC 快速搜索：全空间目标间距离更大 | full | gt | 4.124542 | 1.691298 | 0.002494 | 0.029928 | True | n/a | 3 | ok |
| mfc_fast_dispersion_orth | MFC 快速搜索：正交子空间里目标间距离更大 | orth | gt | 4.124542 | 1.691298 | 0.002494 | 0.029928 | True | n/a | 3 | ok |
| mfc_fast_dispersion_parallel | MFC 快速与慢速搜索：平均发放轴投影未检出显著差异（阴性对照） | parallel | ne | -0.0 | n/a | 1.0 | 1.0 | n/a | True | 3 | ok |
| mtl_fast_dispersion_orth | MTL 快速与慢速搜索：正交子空间未检出显著差异（阴性对照） | orth | ne | 0.003744 | 1.000466 | 0.726368 | 1.0 | n/a | True | 3 | ok |
| mfc_cue_to_search_compression | MFC 从线索到搜索：刺激表征整体更紧凑 | full | lt | -1.740851 | 0.883846 | 0.012469 | 0.062345 | True | n/a | 3 | ok |
| mfc_target_vs_distractor_orth | MFC 正交子空间中目标与干扰项可分离 | orth | gt | 1.505171 | n/a | 0.002494 | 0.029928 | True | n/a | 3 | ok |

## Claims

1. [descriptive / geometry_change] MFC 合成数据中，再注视目标伴随目标间扩散度下降（目标压缩），且在正交子空间保留、在平均发放轴上无差异
   - mfc_target_compression: status=ok, expected=lt, p_raw=0.004988, p_holm=0.034916, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_target_compression_orth: status=ok, expected=lt, p_raw=0.004988, p_holm=0.034916, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_target_compression_parallel: status=ok, expected=ne, p_raw=1.0, p_holm=1.0, significant_holm_0_05=False, direction_match=n/a, null_consistent=True, n_sessions=3
2. [descriptive / geometry_change] MFC 合成数据中，首次注视目标后干扰项扩散度上升（扩张），且在正交子空间保留、在平均发放轴上无差异
   - mfc_distractor_expansion: status=ok, expected=gt, p_raw=0.002494, p_holm=0.029928, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_distractor_expansion_orth: status=ok, expected=gt, p_raw=0.002494, p_holm=0.029928, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_distractor_expansion_parallel: status=ok, expected=ne, p_raw=1.0, p_holm=1.0, significant_holm_0_05=False, direction_match=n/a, null_consistent=True, n_sessions=3
3. [associative / geometry_change] MFC 合成数据中，快搜索时全空间与正交子空间的目标间距离更大，平均发放轴无差异
   - mfc_fast_dispersion_full: status=ok, expected=gt, p_raw=0.002494, p_holm=0.029928, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_fast_dispersion_orth: status=ok, expected=gt, p_raw=0.002494, p_holm=0.029928, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3
   - mfc_fast_dispersion_parallel: status=ok, expected=ne, p_raw=1.0, p_holm=1.0, significant_holm_0_05=False, direction_match=n/a, null_consistent=True, n_sessions=3
4. [descriptive / single_contrast] MFC 快慢搜索沿平均发放轴的投影未检出显著差异
   - mfc_fast_dispersion_parallel: status=ok, expected=ne, p_raw=1.0, p_holm=1.0, significant_holm_0_05=False, direction_match=n/a, null_consistent=True, n_sessions=3
5. [descriptive / single_contrast] MTL 阴性对照中快慢搜索的正交子空间扩散度未检出显著差异
   - mtl_fast_dispersion_orth: status=ok, expected=ne, p_raw=0.726368, p_holm=1.0, significant_holm_0_05=False, direction_match=n/a, null_consistent=True, n_sessions=3
6. [descriptive / single_contrast] MFC 从线索期进入搜索期后，刺激表征整体更紧凑
   - mfc_cue_to_search_compression: status=ok, expected=lt, p_raw=0.012469, p_holm=0.062345, significant_holm_0_05=False, direction_match=True, null_consistent=n/a, n_sessions=3
7. [descriptive / single_contrast] MFC 正交子空间中的目标质心与干扰项质心可分离
   - mfc_target_vs_distractor_orth: status=ok, expected=gt, p_raw=0.002494, p_holm=0.029928, significant_holm_0_05=True, direction_match=True, null_consistent=n/a, n_sessions=3

## PCA embeddings (per session)

- mfc_s1: explained variance ratio 0.306, 0.286, 0.244
- mfc_s2: explained variance ratio 0.307, 0.286, 0.244
- mfc_s3: explained variance ratio 0.307, 0.286, 0.244
- mtl_s1: explained variance ratio 0.287, 0.268, 0.268
- mtl_s2: explained variance ratio 0.287, 0.268, 0.268
- mtl_s3: explained variance ratio 0.287, 0.268, 0.268

## Interpretation rule

- Permutation p-values test label exchangeability only; they do not establish causation.
- permutation_p is uncorrected per contrast; p_holm is Holm-adjusted across evaluable contrasts. Use p_holm for confirmatory claims or pre-register primary contrasts.
- For expected lt/gt: direction_match plus p_holm < 0.05 (significant_holm_0_05) supports a confirmatory descriptive/associative reading; raw p is descriptive only.
- For expected ne: direction_match is n/a; read null_consistent (p >= 0.05) as absence of evidence against the null, not proof of equivalence.
- Replication, controls, and pre-registration are outside what this script can prove.
