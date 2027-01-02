;; HL · 24 binary actuators. One WebAssembly module, no imports.
;; Each row contains a 3-byte signed axis followed by three 24-bit motor commands.
(module
  (memory 1)
  (data (i32.const 0) "@DATA@")
  ;; Squared error of one coordinate in units of 1/127.
  (func (param f64 i32) (result f64)
    local.get 0 i32.const 127 f64.convert_i32_s f64.mul
    local.get 1 i32.load8_s f64.convert_i32_s f64.sub
    local.tee 0 local.get 0 f64.mul)
  ;; step(gx, gy, gz, tick) -> unsigned 0xRRMMMMMM, R=row, M=motor bits.
  ;; Locals 4,5 are the current and selected byte addresses. 6,7 are costs.
  (func (export "step") (param f64 f64 f64 i32) (result i32)
    (local i32 i32 f64 f64)
    f64.const inf local.set 6
    loop
      local.get 0 local.get 4 call 0
      local.get 1 local.get 4 i32.const 1 i32.add call 0 f64.add
      local.get 2 local.get 4 i32.const 2 i32.add call 0 f64.add
      local.tee 7 local.get 6 f64.lt
      if
        local.get 7 local.set 6
        local.get 4 local.set 5
      end
      local.get 4 i32.const 12 i32.add local.tee 4 i32.const @SIZE@ i32.lt_u br_if 0
    end
    local.get 5
    local.get 3 i32.const 9 i32.ge_u local.get 3 i32.const 25 i32.ge_u
    i32.add i32.const 3 i32.mul i32.add
    i32.load offset=3 align=1 i32.const 16777215 i32.and
    local.get 5 i32.const 12 i32.div_u i32.const 24 i32.shl i32.or))
