;; HL · 24 binary actuators. One WebAssembly module, no imports.
;; Each row contains a 3-byte signed axis followed by three 24-bit motor commands.
(module
  (memory 1)
  (data (i32.const 0) "\be\4c\4d\8c\f3\42\05\80\11\11\90\19\3f\48\54\1c\17\53\14\c0\11\d8\e6\6b\5e\34\44\3e\ba\24\f2\06\0b\77\bc\84\17\57\59\20\52\c2\94\96\19\90\9e\3a\99\2d\3b\8c\f3\42\05\80\51\95\10\51\31\1a\72\8c\cb\42\59\9c\31\8c\f7\52\cd\2a\6c\9d\9b\98\7c\03\d4\75\87\b1\01\fa\7f\9a\13\41\51\46\33\98\f4\68\5b\f9\58\1c\13\56\ec\d4\b0\f4\e1\7b\aa\00\5d\88\f3\42\05\94\11\d1\94\33\cb\f0\72\50\92\43\90\dc\13\39\cc\ef\2f\d5\6e\08\73\02\1d\d2\13\58\e3\31\f7\c6\71\10\11\83\10\cc\31\d8\46\46\a0\cd\41\8c\f3\42\05\80\71\dd\f3\42\c6\b4\53\9c\f7\c3\d9\d6\07\45\c3\52\f5\9d\4f\9c\c8\ca\01\98\11\08\fb\d6\2b\a6\4f\8c\f3\42\05\c2\51\95\b0\51\5c\c4\40\a8\f2\43\0c\e0\02\11\d2\31\05\1f\7b\54\13\e2\80\a8\c2\68\f6\7d\f0\58\5a\9c\b5\6a\0d\f6\93\79\8f\a7")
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
      local.get 4 i32.const 12 i32.add local.tee 4 i32.const 240 i32.lt_u br_if 0
    end
    local.get 5
    local.get 3 i32.const 9 i32.ge_u local.get 3 i32.const 25 i32.ge_u
    i32.add i32.const 3 i32.mul i32.add
    i32.load offset=3 align=1 i32.const 16777215 i32.and
    local.get 5 i32.const 12 i32.div_u i32.const 24 i32.shl i32.or))
