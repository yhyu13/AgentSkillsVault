module.exports = ({ makeBuilder, makeSculpt, KIT: K }) => ({
  id: 'cindy-mascot',
  name: 'Cindy',
  seed: 5,
  build(seed) {
    const palette = [0x071015, 0x0f2b33, 0x1d4f5e, 0x2f8794, 0x63c6c0,
                     0xdff5ee, 0xffd166, 0xf28f5c, 0xfff6e0, 0x7ef0ff];
    const B = makeBuilder(seed, palette);
    const S = K.sculpt(makeSculpt(B));

    const body = { r: [3, 4, 5] };
    const head = { r: [3, 4, 5] };
    const dark = { r: [0, 1, 1] };
    const cream = { r: [5, 5, 8] };
    const coral = { r: [7, 7, 8] };
    const glow = { r: [9, 9, 9], em: true };
    const gold = { r: [6, 6, 8] };
    const floor = { r: [1, 2, 3] };

    S.ground(floor, { rad: 4.2, res: 0.2 });

    // body and belly plate
    S.ball([0, 1.45, 0], [0.95, 0.95, 0.8], body, { res: 0.08 });
    S.ball([0, 1.42, 0.5], [0.62, 0.56, 0.2], cream, { res: 0.08 });

    // head and visor
    S.ball([0, 3.0, 0], [1.15, 1.0, 1.0], head, { res: 0.08 });
    S.ball([0, 3.05, 0.82], [0.8, 0.46, 0.16], dark, { res: 0.06 });
    // glowing eyes
    S.ball([-0.32, 3.08, 0.99], 0.12, glow, { res: 0.04 });
    S.ball([0.32, 3.08, 0.99], 0.12, glow, { res: 0.04 });

    // ear discs
    S.ball([-1.12, 3.0, 0], [0.22, 0.42, 0.42], coral, { res: 0.07 });
    S.ball([1.12, 3.0, 0], [0.22, 0.42, 0.42], coral, { res: 0.07 });

    // antenna
    S.tube([[0, 3.88, 0], [0, 4.35, 0]], 0.055, 0.045, dark, { res: 0.05 });
    S.ball([0, 4.45, 0], 0.16, glow, { res: 0.05 });

    // arms
    S.ball([-0.98, 1.55, 0.05], [0.26, 0.34, 0.26], body, { res: 0.07 });
    S.ball([0.98, 1.55, 0.05], [0.26, 0.34, 0.26], body, { res: 0.07 });

    // feet
    S.ball([-0.42, 0.5, 0.16], [0.32, 0.2, 0.44], dark, { res: 0.07 });
    S.ball([0.42, 0.5, 0.16], [0.32, 0.2, 0.44], dark, { res: 0.07 });

    // chest letter C: a ring with a bite taken out of its right side
    S.torus([0, 1.48, 0.9], 0.32, 0.08, gold, { res: 0.04, ax: [[1, 0, 0], [0, 0, 1], [0, -1, 0]] });
    S.box([0.46, 1.48, 0.9], [0.34, 0.26, 0.3], gold, { neg: true, res: 0.04 });

    S.bake();
    return B.finish({
      cam: { target: [0, 2.15, 0], dist: 9.2, pitch: 0.1, yaw: 0.42 },
      detail: 15, dither: 0.2, radius: 5
    });
  }
});
