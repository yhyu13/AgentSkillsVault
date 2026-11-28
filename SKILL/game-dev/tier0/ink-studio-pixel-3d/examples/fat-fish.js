module.exports = ({ makeBuilder, makeSculpt, KIT: K }) => ({
  id: 'fat-fish',
  name: 'Fat Fish',
  seed: 11,
  build(seed) {
    const palette = [0x05090f, 0x0d2230, 0x1b3b4a, 0x2f6470, 0x63a89f,
                     0xe7ecd9, 0xffd97a, 0xf59b4a, 0xd9652f, 0xfff3d6, 0x8f2d1f];
    const B = makeBuilder(seed, palette);
    const S = K.sculpt(makeSculpt(B));

    const body = { r: [8, 7, 7, 9] };
    const belly = { r: [6, 9, 5] };
    const fin = { r: [7, 8, 9] };
    const dark = { r: [1, 1, 2] };
    const white = { r: [5, 5, 9] };
    const water = { r: [1, 2, 3] };

    S.ground(water, { rad: 6, res: 0.2 });

    // fat body: three stacked ellipsoids
    S.ball([0, 2.0, 0], [1.9, 1.3, 1.15], body, { res: 0.09 });
    S.ball([0.25, 1.62, 0], [1.55, 0.78, 1.05], belly, { res: 0.1 });
    S.ball([1.25, 2.02, 0], [0.95, 1.0, 0.98], body, { res: 0.1 });

    // forked tail
    S.ball([-2.35, 2.05, 0], [0.55, 1.05, 0.14], fin, { res: 0.1 });
    S.ball([-2.95, 2.05, 0], [0.5, 0.5, 0.5], dark, { neg: true, res: 0.1 });

    // dorsal and side fins
    S.ball([-0.25, 3.2, 0], [0.62, 0.42, 0.12], fin, { res: 0.1 });
    S.ball([0.7, 1.75, 1.0], [0.45, 0.26, 0.1], fin, { res: 0.1 });
    S.ball([0.7, 1.75, -1.0], [0.45, 0.26, 0.1], fin, { res: 0.1 });

    // eye
    S.ball([1.62, 2.38, 0.72], 0.24, white, { res: 0.07 });
    S.ball([1.72, 2.4, 0.86], 0.12, dark, { res: 0.06 });
    // carved mouth
    S.box([2.12, 1.82, 0], [0.16, 0.09, 0.42], dark, { neg: true, res: 0.08 });

    // bubbles
    S.ball([2.0, 3.4, 0.4], 0.16, white, { res: 0.05 });
    S.ball([2.35, 3.9, 0.2], 0.1, white, { res: 0.05 });
    S.ball([1.7, 4.2, 0.1], 0.07, white, { res: 0.05 });

    S.bake();
    return B.finish({
      cam: { target: [0, 2.1, 0], dist: 9.5, pitch: 0.12, yaw: 0.55 },
      detail: 15, dither: 0.22, radius: 6
    });
  }
});
