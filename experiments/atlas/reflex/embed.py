"""Embed the original transition table unchanged. Feedback sees current observations only."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "generalize"))
import make

WRAPPER = r"""
/* Preserving the grasp used to train the successor is useful on the first
 * two stages. Only a leaf receives wrist adjustments, updated at 20 Hz. */
typedef struct {
    tree_state current;
    double change[2];
} hl_state;

int hl_step(hl_state *s,const double *o,unsigned t,double *out) {
    if(!s || !o || !out) return -1;
    if(tree_step(&s->current,o,t,out)) return -2;
    unsigned age=t-s->current.start;
    if (!age) s->change[0]=s->change[1]=0.;
    unsigned first_leaf=read16(parameters)+read16(parameters+2);
    if (s->current.node>=first_leaf && age>=BEGIN_TICK) {
        if (age%5==0) {
            correct(s->change,o,out,settings);
        } else {
            out[0]=limit(out[0]+s->change[0]/.3495,-1.,1.);
            out[1]=limit(out[1]+s->change[1]/.7,-1.,1.);
        }
    }
    return 0;
}
"""


def template(folder):
    parsed = json.loads((folder / "wrist.json").read_text())
    values = parsed["gains"]
    if len(values) != 9 or int(values[-1]) % 5 or not 45 <= values[-1] <= 110:
        raise ValueError("Bad timing")
    numbers = ",".join(str(float(x)) for x in values[:8])
    base = (
        (make.CPU / "graph.h")
        .read_text()
        .replace("hl_state", "tree_state")
        .replace("hl_step", "tree_step")
    )
    constants = "static const double settings[8]={" + numbers + "};"
    text = "\n".join(
        [
            base,
            (HERE / "formula.h").read_text(),
            constants,
            WRAPPER.replace("BEGIN_TICK", str(int(values[-1]))),
        ]
    )
    out = folder / "reflex-source.h"
    out.write_text(text)
    return out


def build(folder=make.ROOT):
    (folder / "reflex.bin").write_bytes((folder / "plan.bin").read_bytes())
    return make.build("reflex", folder, template(folder))


if __name__ == "__main__":
    print(build())
