// 原片风格的行为树最小内核（BV18BFKzDETh《游戏AI行为树：代码实战》）
//
// 来源标注：
// - BTStatus / BTNode / Sequence / Selector / Condition / Action /
//   BTDecorator / RepeatForever / Inverter / CombatAI 结构 / setInterval 脉冲
//   来自原片 [00:00-02:09] 的设计与讲解。
// - 组合节点用 current 索引记住 Running 位置、attackPlayer 的两 tick 前摇
//   （展示 Running 返回路径）、tick 日志输出，是便于落地的工程补全（延伸设计）。
//
// 运行（Node 22 类型转换模式，不依赖 tsc）：
//   node --experimental-transform-types examples/combat-ai.ts

export enum BTStatus {
  Success = "Success",
  Failure = "Failure",
  Running = "Running",
}

export abstract class BTNode {
  abstract tick(): BTStatus;
}

export class Sequence extends BTNode {
  private readonly children: BTNode[];
  private current = 0;

  constructor(...children: BTNode[]) {
    super();
    if (children.length === 0) throw new Error("Sequence 至少需要一个子节点");
    this.children = children;
  }

  tick(): BTStatus {
    while (this.current < this.children.length) {
      const status = this.children[this.current].tick();
      if (status === BTStatus.Running) return BTStatus.Running;
      if (status === BTStatus.Failure) {
        this.current = 0;
        return BTStatus.Failure;
      }
      this.current += 1;
    }
    this.current = 0;
    return BTStatus.Success;
  }
}

export class Selector extends BTNode {
  private readonly children: BTNode[];
  private current = 0;

  constructor(...children: BTNode[]) {
    super();
    if (children.length === 0) throw new Error("Selector 至少需要一个子节点");
    this.children = children;
  }

  tick(): BTStatus {
    while (this.current < this.children.length) {
      const status = this.children[this.current].tick();
      if (status === BTStatus.Running) return BTStatus.Running;
      if (status === BTStatus.Success) {
        this.current = 0;
        return BTStatus.Success;
      }
      this.current += 1;
    }
    this.current = 0;
    return BTStatus.Failure;
  }
}

export class Condition extends BTNode {
  constructor(private readonly predicate: () => boolean) {
    super();
  }

  tick(): BTStatus {
    return this.predicate() ? BTStatus.Success : BTStatus.Failure;
  }
}

export class Action extends BTNode {
  constructor(private readonly behavior: () => BTStatus) {
    super();
  }

  tick(): BTStatus {
    return this.behavior();
  }
}

export abstract class BTDecorator extends BTNode {
  constructor(protected readonly child: BTNode) {
    super();
  }
}

export class RepeatForever extends BTDecorator {
  tick(): BTStatus {
    this.child.tick();
    return BTStatus.Running;
  }
}

export class Inverter extends BTDecorator {
  tick(): BTStatus {
    const status = this.child.tick();
    if (status === BTStatus.Success) return BTStatus.Failure;
    if (status === BTStatus.Failure) return BTStatus.Success;
    return BTStatus.Running;
  }
}

export interface CombatState {
  hp: number;
  maxHp: number;
  target: string | null;
  targetHp: number;
  attackPending: number;
  ticks: number;
}

export class CombatAI {
  public readonly state: CombatState;
  public readonly tree: BTNode;

  constructor(state: Partial<CombatState> = {}) {
    this.state = {
      hp: 25,
      maxHp: 100,
      target: "wild_zubat",
      targetHp: 60,
      attackPending: 0,
      ticks: 0,
      ...state,
    };
    this.tree = new RepeatForever(
      new Sequence(
        new Selector(
          new Inverter(new Condition(() => this.state.hp <= 30)),
          new Condition(() => this.state.target !== null),
        ),
        new Action(() => this.attackPlayer()),
      ),
    );
  }

  attackPlayer(): BTStatus {
    if (this.state.target === null) return BTStatus.Failure;
    if (this.state.attackPending < 1) {
      this.state.attackPending += 1;
      return BTStatus.Running;
    }
    this.state.attackPending = 0;
    this.state.targetHp = Math.max(0, this.state.targetHp - 12);
    if (this.state.targetHp === 0) this.state.target = null;
    return BTStatus.Success;
  }

  pulse(): BTStatus {
    this.state.ticks += 1;
    const status = this.tree.tick();
    console.log(
      "[tick " + this.state.ticks + "] hp=" + this.state.hp + " target=" + (this.state.target ?? "none") +
      " targetHp=" + this.state.targetHp + " status=" + status,
    );
    return status;
  }
}

const isDirectRun = typeof process !== "undefined" && typeof process.argv?.[1] === "string" &&
  /combat-ai\.(ts|js)$/.test(process.argv[1]);

if (isDirectRun) {
  const ai = new CombatAI();
  const timer = setInterval(() => {
    const status = ai.pulse();
    if (ai.state.ticks >= 6) {
      clearInterval(timer);
      console.log("done: lastStatus=" + status + " targetHp=" + ai.state.targetHp);
    }
  }, 40);
}
