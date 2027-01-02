;; HL · 24 binary actuators. One WebAssembly module, no imports.
;; Each row contains a 3-byte signed axis followed by three 24-bit motor commands.
(module
  (memory 1)
  (data (i32.const 0) "\42\d7\65\88\76\c3\59\91\55\88\b7\53\b3\e4\61\10\b3\41\30\44\92\c0\52\5a\fe\0c\7e\78\17\66\68\0a\52\a0\f2\55\a7\29\50\18\13\c3\10\cc\16\98\c7\4e\20\be\68\08\12\41\40\dc\13\3c\d7\4e\c2\b0\4d\bc\db\65\59\70\d2\8d\a3\c5\05\4e\64\54\13\e2\80\a8\e2\68\f6\7d\54\be\45\18\17\f0\84\4a\44\2c\44\d8\00\e0\7b\1c\97\42\50\cc\16\ad\0f\4e\c7\57\49\9c\53\06\11\c9\17\9c\53\06\9f\b2\1a\08\75\41\49\8c\51\37\ca\98\e4\a9\58\a4\f3\c3\b5\90\14\75\92\15\41\4c\4e\0c\60\eb\d4\10\66\2c\60\8b\ea\68\46\84\13\f2\80\28\c2\58\f6\7d\9b\e3\48\9c\f7\e3\59\d0\c7\45\c3\10\a2\4f\21\1c\db\42\25\b0\11\19\90\11\cb\df\6f\9c\f3\42\09\12\51\79\4d\27\2a\2f\6e\58\1b\63\b0\0e\02\d0\a6\cd\19\61\4e\04\66\6b\78\c4\46\90\e8\2b\6d\e4\3b\10\92\33\10\9e\13\98\4c\22\60\10\52\50\17\e2\40\0a\42\a8\72\55\19\9a\47\8c\f3\c3\15\80\71\9d\f2\42\2f\f9\76\e8\6f\2b\50\ce\30\78\62\fb\d7\35\6c\80\d0\42\94\98\11\3d\80\81\5d\3f\3a\54\33\c3\00\98\01\d4\03\c3\cd\f7\74\84\f3\40\2d\80\71\dd\f3\42")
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
      local.get 4 i32.const 12 i32.add local.tee 4 i32.const 312 i32.lt_u br_if 0
    end
    local.get 5
    local.get 3 i32.const 9 i32.ge_u local.get 3 i32.const 25 i32.ge_u
    i32.add i32.const 3 i32.mul i32.add
    i32.load offset=3 align=1 i32.const 16777215 i32.and
    local.get 5 i32.const 12 i32.div_u i32.const 24 i32.shl i32.or))
