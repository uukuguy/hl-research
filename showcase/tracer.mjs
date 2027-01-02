// The same 201 projected pen-cap positions drive both the live scrubber and the short film.
export function penTrajectory(rig) {
  const line = rig.querySelector("#cap-path");
  const points = line.getAttribute("points").split(" ");
  const pointer = rig.querySelector("#cap-pointer");
  return (tick) => {
    line.setAttribute("points", points.slice(0, tick + 1).join(" "));
    pointer.setAttribute("transform", "translate(" + points[tick] + ")");
  };
}
