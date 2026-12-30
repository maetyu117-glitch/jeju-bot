// 3D 주사위 (SceneKit). 물리로 한 번 굴린 뒤, 같은 움직임에 눈만 바꿔 36가지 결과를 그림. deploy/make_dice.py 가 미리 만들어 둠 (봇이 도는 동안에는 안 씀)
// combos 가 [a, b, 당첨] 이면 홀짝·대결용: 둘 다 빨간 주사위, 당첨이면 가운데서 금화
// 표준입력 JSON {seed, combos:[[나, 수빈이]], w, h, fps, only?, dir} → dir/<나><수빈이>.raw (BGRA) + dir/hits.json
import SceneKit
import Metal
import AppKit

struct In: Codable { let seed: Int; let combos: [[Int]]; let w: Int; let h: Int; let fps: Int; let only: [Double]?; let dir: String }
let inp = try JSONDecoder().decode(In.self, from: FileHandle.standardInput.readDataToEndOfFile())
typealias V = SCNVector3
func rgb(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) -> NSColor { NSColor(srgbRed: r, green: g, blue: b, alpha: a) }
func canvas(_ w: Int, _ h: Int, _ f: (CGContext) -> Void) -> CGImage {
    let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    f(c); return c.makeImage()!
}
func grad(_ cols: [NSColor], _ loc: [CGFloat]) -> CGGradient { CGGradient(colorsSpace: nil, colors: cols.map { $0.cgColor } as CFArray, locations: loc)! }
func prog(_ t: Double, _ s: Double, _ d: Double) -> Double { max(0, min(1, (t - s) / d)) }
func smooth(_ p: Double) -> Double { p * p * (3 - 2 * p) }
func pbr(_ c: Any, metal: Double, rough: Double, emit: NSColor? = nil) -> SCNMaterial {
    let m = SCNMaterial(); m.lightingModel = .physicallyBased; m.diffuse.contents = c; m.metalness.contents = metal; m.roughness.contents = rough; if let e = emit { m.emission.contents = e }; return m
}
var rs = UInt64(inp.seed) &* 7919 &+ 17
func rnd(_ a: Double, _ b: Double) -> Double { rs = rs &* 6364136223846793005 &+ 1442695040888963407; return a + (b - a) * Double(rs >> 40) / Double(1 << 24) }

// ---------------------------------------------------------------- 주사위 면
let S = 512
let spots: [Int: [(Double, Double)]] = [1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, 1), (1, 1), (-1, -1), (1, -1)], 5: [(-1, 1), (1, 1), (0, 0), (-1, -1), (1, -1)], 6: [(-1, 1), (1, 1), (-1, 0), (1, 0), (-1, -1), (1, -1)]]
func pips(_ v: Int) -> [(CGPoint, Double)] { spots[v]!.map { (CGPoint(x: 256 + $0.0 * 118, y: 256 + $0.1 * 118), v == 1 ? 68.0 : 46.0) } }
func face(_ v: Int, _ base: [NSColor], _ pip: [NSColor], _ edge: NSColor) -> CGImage {
    canvas(S, S) { c in
        c.drawRadialGradient(grad(base, [0, 1]), startCenter: CGPoint(x: 256, y: 256), startRadius: 0, endCenter: CGPoint(x: 256, y: 256), endRadius: 370, options: .drawsAfterEndLocation)
        for (p, r) in pips(v) {
            c.setFillColor(edge.cgColor); c.fillEllipse(in: CGRect(x: p.x - r - 6, y: p.y - r - 6, width: 2 * r + 12, height: 2 * r + 12))
            c.saveGState(); c.addEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r)); c.clip()
            c.drawRadialGradient(grad(pip, [0, 1]), startCenter: CGPoint(x: p.x, y: p.y - r * 0.35), startRadius: 0, endCenter: p, endRadius: r, options: .drawsAfterEndLocation); c.restoreGState()
        }
    }
}
func bump(_ v: Int) -> CGImage {  // 눈이 오목하게 파인 결
    var px = [UInt8](repeating: 0, count: S * S * 4); let ps = pips(v)
    for y in 0..<S { for x in 0..<S {
        var nx = 0.0, ny = 0.0
        for (p, r0) in ps { let r = r0 + 6, dx = Double(x) - p.x, dy = Double(S - 1 - y) - p.y, d = (dx * dx + dy * dy).squareRoot()
            if d < r { let k = d / r * 0.85; nx = -dx / max(d, 1) * k; ny = -dy / max(d, 1) * k } }
        let nz = max(0.2, 1 - nx * nx - ny * ny).squareRoot(), i = (y * S + x) * 4
        px[i] = UInt8(127.5 + 127 * nx); px[i + 1] = UInt8(127.5 + 127 * ny); px[i + 2] = UInt8(127.5 + 127 * nz); px[i + 3] = 255
    } }
    return px.withUnsafeMutableBytes { CGContext(data: $0.baseAddress, width: S, height: S, bitsPerComponent: 8, bytesPerRow: S * 4, space: CGColorSpace(name: CGColorSpace.linearSRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!.makeImage()! }
}
let bumps = (1...6).map(bump)
func mats(_ base: [NSColor], _ pip: [NSColor], _ edge: NSColor) -> [SCNMaterial] {
    (1...6).map { v in let m = pbr(face(v, base, pip, edge), metal: 0, rough: 0.16); m.normal.contents = bumps[v - 1]; m.clearCoat.contents = 1.0; m.clearCoatRoughness.contents = 0.04
        for p in [m.diffuse, m.normal] { p.mipFilter = .linear; p.maxAnisotropy = 8 }; return m }
}
let red = mats([rgb(0.86, 0.03, 0.07), rgb(0.50, 0.0, 0.03)], [rgb(1, 0.98, 0.93), rgb(0.86, 0.82, 0.76)], rgb(0.30, 0, 0.02))
let ivory = mats([rgb(0.72, 0.69, 0.62), rgb(0.55, 0.50, 0.42)], [rgb(0.10, 0.10, 0.13), rgb(0.01, 0.01, 0.02)], rgb(0.62, 0.55, 0.42))

// ---------------------------------------------------------------- 무대
let scene = SCNScene(), root = scene.rootNode
scene.lightingEnvironment.contents = canvas(1024, 512) { c in
    c.drawLinearGradient(grad([rgb(0.02, 0.015, 0.02), rgb(0.10, 0.07, 0.07), rgb(0.26, 0.20, 0.17)], [0, 0.5, 1]), start: .zero, end: CGPoint(x: 0, y: 512), options: [])
    for (x, y, w, h, v, warm) in [(80, 300, 130, 110, 1.0, 1.0), (330, 360, 170, 70, 1.0, 0.86), (600, 330, 120, 120, 1.0, 0.95), (850, 290, 60, 170, 1.0, 0.8)] as [(Double, Double, Double, Double, Double, Double)] {
        c.setShadow(offset: .zero, blur: 40, color: rgb(1, 0.85, 0.6, 0.8).cgColor); c.setFillColor(rgb(v, v * (0.86 + 0.14 * warm), v * warm * 0.92).cgColor); c.fill(CGRect(x: x, y: y, width: w, height: h))
    }
}
scene.lightingEnvironment.intensity = 0.95
scene.background.contents = rgb(0.012, 0.008, 0.012)
let felt = canvas(1024, 1024) { c in
    c.setFillColor(rgb(0.012, 0.15, 0.10).cgColor); c.fill(CGRect(x: 0, y: 0, width: 1024, height: 1024)); var s: UInt64 = 5
    for _ in 0..<90000 { s = s &* 6364136223846793005 &+ 1442695040888963407; let x = Double(s >> 54), y = Double((s >> 40) & 1023), k = Double((s >> 30) & 255) / 255
        c.setFillColor((k > 0.5 ? rgb(0.06, 0.32, 0.22, 0.20) : rgb(0, 0.05, 0.03, 0.26)).cgColor); c.fill(CGRect(x: x, y: y, width: 1 + 3 * k, height: 1)) }
}
let table = SCNBox(width: 22.4, height: 0.5, length: 8.4, chamferRadius: 0.02)
let fm = pbr(felt, metal: 0, rough: 0.95); fm.diffuse.wrapS = .repeat; fm.diffuse.wrapT = .repeat; fm.diffuse.contentsTransform = SCNMatrix4MakeScale(9, 3.4, 1); fm.diffuse.mipFilter = .linear; fm.diffuse.maxAnisotropy = 8
table.materials = [fm]; let tn = SCNNode(geometry: table); tn.castsShadow = false; tn.position = V(-5, -0.25, 0); root.addChildNode(tn)
let gold = pbr(rgb(1, 0.72, 0.28), metal: 1, rough: 0.2), wood = pbr(rgb(0.10, 0.025, 0.018), metal: 0.1, rough: 0.25); wood.clearCoat.contents = 1.0; wood.clearCoatRoughness.contents = 0.08
func bar(_ w: Double, _ h: Double, _ l: Double, _ r: Double, _ m: SCNMaterial, _ p: V, solid: Bool = false) {
    let b = SCNBox(width: w, height: h, length: l, chamferRadius: r); b.chamferSegmentCount = 8; b.materials = [m]; let n = SCNNode(geometry: b); n.position = p; root.addChildNode(n)
}
for s in [-1.0, 1.0] {
    bar(23.8, 0.95, 0.8, 0.26, wood, V(-5, 0.18, s * 4.55)); bar(0.8, 0.95, 9.9, 0.26, wood, V(-5 + s * 11.5, 0.18, 0))
    bar(22.2, 0.07, 0.07, 0.03, gold, V(-5, 0.42, s * 4.13)); bar(0.07, 0.07, 8.2, 0.03, gold, V(-5 + s * 11.08, 0.42, 0))
    bar(5.4, 0.012, 0.035, 0, gold, V(s * 2.95, 0.004, 2.75)); bar(5.4, 0.012, 0.035, 0, gold, V(s * 2.95, 0.004, -2.75))  // 자리 표시선
    bar(0.035, 0.012, 5.5, 0, gold, V(s * 5.65, 0.004, 0)); bar(0.035, 0.012, 5.5, 0, gold, V(s * 0.25, 0.004, 0))
}
let A = 1.5  // 주사위 한 변
func die() -> SCNNode { let b = SCNBox(width: A, height: A, length: A, chamferRadius: 0.2); b.chamferSegmentCount = 10; return SCNNode(geometry: b) }
let dice = [die(), die()]; dice.forEach { root.addChildNode($0) }

// ---------------------------------------------------------------- 물리: 1/240 초씩. 직접 셈 (모서리 여덟 점과 바닥의 충돌) → 언제 돌려도 똑같음
struct Body { var p: simd_double3, v: simd_double3, w: simd_double3, q: simd_quatd }
let DT = 1 / 480.0, MU = 0.42, RB = 0.34, R0 = 0.2, HC = 1.5 / 2 - 0.2  // 둥근 모서리 = 안쪽 여덟 점 + 반지름
let I = 1.0 / 6 * A * A
func up(_ q: simd_quatd) -> (Int, Double) {  // 위를 보는 면 (SCNBox 순서: 앞 오른 뒤 왼 위 아래)
    let n: [simd_double3] = [[0, 0, 1], [1, 0, 0], [0, 0, -1], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]
    return n.enumerated().map { ($0.offset, q.act($0.element).y) }.max { $0.1 < $1.1 }!
}
func throwOne(_ x: Double) -> (path: [(simd_double3, simd_quatd)], hits: [(Double, Double)], stop: Double, face: Int)? {
    let ax = simd_normalize(simd_double3(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)))
    let sp = rnd(8, 15)  // 왼쪽에서 낮게 던져 테이블을 가로질러 굴러옴 (도는 방향 = 구르는 방향)
    var b = Body(p: [-9, rnd(1.2, 2.0), 0], v: [sp, rnd(-2.5, 0.5), rnd(-1.3, 1.3)], w: [rnd(-3, 3), rnd(-3, 3), -sp / 0.95 * rnd(0.8, 1.25)], q: simd_quatd(angle: rnd(0, 6), axis: ax))

    var path = [(simd_double3, simd_quatd)](), hits = [(Double, Double)](), stop = 0.0, still = 0
    for k in 0..<Int(4.2 / DT) {
        let t = Double(k) * DT
        path.append((b.p, b.q)); if still > 40 { continue }
        b.v.y -= 21 * DT
        for _ in 0..<4 { for i in 0..<8 {
            let r = b.q.act([i & 1 == 0 ? HC : -HC, i & 2 == 0 ? HC : -HC, i & 4 == 0 ? HC : -HC]) + [0, -R0, 0], y = b.p.y + r.y
            if y > 0.0005 { continue }
            let u = b.v + simd_cross(b.w, r); if u.y >= 0 { continue }
            let n = simd_double3(0, 1, 0), kn = 1 + simd_dot(simd_cross(simd_cross(r, n) / I, r), n), jn = -(1 + (u.y < -0.9 ? RB : 0)) * u.y / kn
            if u.y < -1.0 { if let l = hits.last, t - l.0 < 0.05 { hits[hits.count - 1].1 = max(l.1, -u.y) } else { hits.append((t, -u.y)) } }
            var j = n * jn; let ut = simd_double3(u.x, 0, u.z), s = simd_length(ut)
            if s > 1e-6 { let d = ut / s, kt = 1 + simd_dot(simd_cross(simd_cross(r, d) / I, r), d); j -= d * min(MU * jn, s / kt) }
            b.v += j; b.w += simd_cross(r, j) / I
        } }
        b.p += b.v * DT; b.w *= 1 - 0.35 * DT
        let w = simd_length(b.w); if w > 1e-7 { b.q = simd_normalize(simd_quatd(angle: w * DT, axis: b.w / w) * b.q) }
        let low = (0..<8).map { b.q.act([$0 & 1 == 0 ? HC : -HC, $0 & 2 == 0 ? HC : -HC, $0 & 4 == 0 ? HC : -HC]).y }.min()! + b.p.y - R0
        if low < 0 { b.p.y -= low * 0.2 }
        still = simd_length(b.v) < 0.12 && w < 0.12 && up(b.q).1 > 0.9995 ? still + 1 : 0
        if still == 40 { stop = t }
    }
    let f = up(b.q); if stop == 0 || f.1 < 0.9995 { return nil }
    return (path, hits, stop, f.0)
}
var best: [(path: [(simd_double3, simd_quatd)], hits: [(Double, Double)], stop: Double, face: Int)] = []
var tries = 0
while best.count < 2 && tries < 200000 {
    tries += 1; let i = best.count, x = i == 0 ? -2.1 : 2.1
    guard var r = throwOne(x) else { continue }
    let off = simd_double3(x + rnd(-0.2, 0.2), 0, rnd(-0.35, 0.25)) - simd_double3(r.path.last!.0.x, 0, r.path.last!.0.z)  // 멈추는 자리를 맞춤
    r.path = r.path.map { ($0.0 + off, $0.1) }
    let e = r.path.last!.0
    let last = r.path.last!.1, ea = last.act([1, 0, 0]), eb = last.act([0, 1, 0]), hv = abs(ea.y) < 0.5 ? ea : eb
    let deg = (atan2(hv.z, hv.x) * 180 / Double.pi + 720).truncatingRemainder(dividingBy: 90), yaw = min(deg, 90 - deg)
    let from = i == 0 ? 1.6 : 2.0, to = i == 0 ? 2.8 : 3.3, when = r.stop > from && r.stop < to
    let side = r.path.allSatisfy { $0.0.x < x + 0.6 && abs($0.0.z - e.z) < 1.7 }, clear = r.path[0].0.x > -15 && r.path[0].0.x < (i == 0 ? -8.5 : -7.0)
    let first = Int((r.hits.first?.0 ?? 0) / DT), roll = e.x - r.path[min(first, r.path.count - 1)].0.x  // 바닥에 닿은 뒤 굴러간 거리
    var turn = 0, was = up(r.path[first].1).0
    for k in stride(from: first, to: r.path.count, by: 8) { let f = up(r.path[k].1); if f.1 > 0.8 && f.0 != was { turn += 1; was = f.0 } }  // 면이 바뀐 횟수
    let far = i == 0 || zip(best[0].path, r.path).allSatisfy { simd_length($0.0.0 - $0.1.0) > 2.3 }
    let place = abs(e.x - x) < 0.35 && clear && side && far && roll > (i == 0 ? 5.2 : 7.0) && turn >= (i == 0 ? 5 : 6)
    if place && when && r.hits.count >= 4 && yaw < 32 && yaw > 6 { best.append(r) }
}
if best.count < 2 { FileHandle.standardError.write("no throw\n".data(using: .utf8)!); exit(3) }
let LAND = best.map { $0.stop }.max()!, WIN = LAND + 0.25, END = WIN + 1.5
try JSONSerialization.data(withJSONObject: ["win": WIN, "end": END, "hits": best.flatMap { $0.hits.map { [$0.0, $0.1] } }]).write(to: URL(fileURLWithPath: inp.dir + "/hits.json"))

// 위 면에 v 가 오게 눈 배치 (마주 보는 면 합 7)
func order(_ top: Int, _ v: Int) -> [Int] {
    let opp = [2, 3, 0, 1, 5, 4]; var f = [Int](repeating: 0, count: 6); f[top] = v; f[opp[top]] = 7 - v
    var left = [1, 2, 3].filter { $0 != v && $0 != 7 - v }
    for k in 0..<6 where f[k] == 0 { let a = left.removeFirst(); f[k] = a; f[opp[k]] = 7 - a }
    return f
}

// ---------------------------------------------------------------- 빛 · 카메라 · 이긴 쪽 효과
let sl = SCNLight(); sl.type = .spot; sl.color = rgb(1, 0.93, 0.80); sl.intensity = 1500; sl.spotInnerAngle = 30; sl.spotOuterAngle = 78; sl.castsShadow = true; sl.shadowMapSize = CGSize(width: 2048, height: 2048); sl.shadowRadius = 7; sl.shadowSampleCount = 24; sl.shadowColor = NSColor(white: 0, alpha: 0.8)
let sn = SCNNode(); sn.light = sl; sn.position = V(-2.4, 9.5, 3.2); root.addChildNode(sn); sn.look(at: V(0, 0, 0))
let rim = SCNLight(); rim.type = .omni; rim.intensity = 260; rim.color = rgb(0.6, 0.75, 1); let rn = SCNNode(); rn.light = rim; rn.position = V(3, 5, -8); root.addChildNode(rn)
let glow = SCNPlane(width: 4.6, height: 4.6); let gm = SCNMaterial(); gm.lightingModel = .constant; gm.blendMode = .add; gm.writesToDepthBuffer = false
gm.diffuse.contents = canvas(512, 512) { c in
    c.drawRadialGradient(grad([rgb(1, 0.62, 0.16, 0.42), rgb(1, 0.45, 0.08, 0.20), rgb(1, 0.5, 0.1, 0)], [0, 0.55, 1]), startCenter: CGPoint(x: 256, y: 256), startRadius: 0, endCenter: CGPoint(x: 256, y: 256), endRadius: 256, options: [])
}
glow.materials = [gm]; let gn = SCNNode(geometry: glow); gn.eulerAngles.x = -.pi / 2; gn.castsShadow = false; root.addChildNode(gn)
let ringG = SCNTorus(ringRadius: 1.5, pipeRadius: 0.035); ringG.ringSegmentCount = 120; ringG.materials = [pbr(NSColor.black, metal: 0, rough: 1, emit: rgb(1, 0.74, 0.28))]; let ring = SCNNode(geometry: ringG); ring.castsShadow = false; root.addChildNode(ring)
let wl = SCNLight(); wl.type = .omni; wl.color = rgb(1, 0.75, 0.35); wl.attenuationEndDistance = 7; let wn = SCNNode(); wn.light = wl; root.addChildNode(wn)
let coinG = SCNCylinder(radius: 0.15, height: 0.035); coinG.materials = [pbr(rgb(1, 0.70, 0.22), metal: 1, rough: 0.22, emit: rgb(0.30, 0.17, 0.02))]
struct Bit { let n: SCNNode, v: V, w: V }
let bits = (0..<46).map { _ -> Bit in let n = SCNNode(geometry: coinG); root.addChildNode(n); let a = rnd(0, 6.283), s = rnd(1.2, 3.6); return Bit(n: n, v: V(cos(a) * s, rnd(4.5, 8.5), sin(a) * s), w: V(rnd(-12, 12), rnd(-5, 5), rnd(-12, 12))) }

let cam = SCNCamera(); cam.fieldOfView = 36; cam.wantsHDR = true; cam.wantsExposureAdaptation = false; cam.exposureOffset = 0.1
cam.bloomIntensity = 0.45; cam.bloomThreshold = 1.0; cam.bloomBlurRadius = 14; cam.vignettingIntensity = 0.8; cam.vignettingPower = 0.9; cam.contrast = 0.1; cam.saturation = 1.12; cam.motionBlurIntensity = 0
let cn = SCNNode(); cn.camera = cam; root.addChildNode(cn)

func at(_ i: Int, _ t: Double) -> (simd_double3, simd_quatd) { let p = best[i].path; return p[max(0, min(p.count - 1, Int(t / DT)))] }
func pose(_ t: Double, _ win: Int) {
    for i in 0..<2 { let (p, q) = at(i, t); dice[i].simdPosition = simd_float3(p); dice[i].simdOrientation = simd_quatf(ix: Float(q.imag.x), iy: Float(q.imag.y), iz: Float(q.imag.z), r: Float(q.real)) }
    let on = win < 0 ? 0 : prog(t, WIN, 0.3), u = t - WIN, both = win == 2, mid = (at(0, 9).0 + at(1, 9).0) / 2, c = both ? mid : at(max(0, win), 9).0
    gn.position = V(c.x, 0.012, c.z); gm.transparency = CGFloat(on * (0.85 + 0.15 * sin(u * 7))); gn.isHidden = on <= 0
    let k = (0.7 + 0.45 * (1 - pow(1 - on, 3))) * (both ? 1.95 : 1), gs = both ? 2.0 : 1; gn.scale = V(gs, gs, 1); ring.position = V(c.x, 0.03, c.z); ring.scale = V(k, k, k); ring.isHidden = on <= 0
    wn.position = V(c.x, 2.7, c.z + 1.6); wl.intensity = CGFloat(on * (260 + 900 * exp(-max(0, u) * 5)))
    sl.intensity = CGFloat(1500 - 450 * on)
    for b in bits { b.n.isHidden = !(win == 0 || both) || u <= 0; if b.n.isHidden { continue }  // 내가 이기면 금화가 튐
        var y = 0.6 + Double(b.v.y) * u - 10 * u * u; let done = y < 0.03; if done { y = 0.03 }
        let g = done ? (Double(b.v.y) + (Double(b.v.y) * Double(b.v.y) + 24).squareRoot()) / 20 : u, e = min(u, g)
        b.n.position = V(c.x + Double(b.v.x) * e * 0.9, y, c.z + Double(b.v.z) * e * 0.9); b.n.eulerAngles = done ? V(0, Double(b.w.y), 0) : V(Double(b.w.x) * u, Double(b.w.y) * u, Double(b.w.z) * u) }
    // 카메라: 낮게 따라가다가 위로 올라와 눈을 보여 줌
    let e = smooth(prog(t, 0.7, LAND - 0.8)); var shake = 0.0
    for r in best { for (ht, hv) in r.hits where t >= ht { let dt = t - ht; shake += min(1.0, hv / 9) * exp(-dt * 16) * sin(dt * 90) * 0.045 } }
    let a = 0.20 * (1 - e) + 0.03 * sin(t * 0.9), d = 7.6 - 1.5 * e, h = 4.6 + 3.8 * e, cx = min(0, max(-6.5, (at(0, t).0.x + at(1, t).0.x) / 2 * 0.5)) * (1 - e)
    sn.position = V(-2.4 + cx, 9.5, 3.2); sn.look(at: V(cx, 0, 0)); rn.position.x = CGFloat(3 + cx)  // 빛도 따라감
    cn.position = V(cx + sin(a) * d, h + shake, cos(a) * d * (1 - 0.10 * e)); cn.look(at: V(cx, 0.75 - 0.35 * e, -0.5 + 0.6 * e), up: V(0, 1, 0), localFront: V(0, 0, -1))
}
let ren = SCNRenderer(device: MTLCreateSystemDefaultDevice()!, options: nil); ren.scene = scene; ren.pointOfView = cn; ren.isPlaying = false
SCNTransaction.disableActions = true
var buf = [UInt8](repeating: 0, count: inp.w * inp.h * 4)
let ctx = CGContext(data: &buf, width: inp.w, height: inp.h, bitsPerComponent: 8, bytesPerRow: inp.w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
let times = inp.only.map { $0.map { $0 < 0 ? END : $0 } } ?? (0...Int(END * Double(inp.fps))).map { Double($0) / Double(inp.fps) }
for c in inp.combos {
    for i in 0..<2 { dice[i].geometry!.materials = order(best[i].face, c[i]).map { (i == 0 || c.count == 3 ? red : ivory)[$0 - 1] } }
    let win = c.count == 3 ? (c[2] == 1 ? 2 : -1) : c[0] > c[1] ? 0 : c[1] > c[0] ? 1 : -1, path = inp.dir + "/" + c.map { String($0) }.joined() + ".raw"
    FileManager.default.createFile(atPath: path, contents: nil); let out = FileHandle(forWritingAtPath: path)!
    for t in times { autoreleasepool {
        SCNTransaction.begin(); SCNTransaction.disableActions = true; pose(t, win); SCNTransaction.commit(); SCNTransaction.flush()
        let im = ren.snapshot(atTime: t, with: CGSize(width: inp.w, height: inp.h), antialiasingMode: .multisampling4X); var r = CGRect(x: 0, y: 0, width: inp.w, height: inp.h)
        ctx.draw(im.cgImage(forProposedRect: &r, context: nil, hints: nil)!, in: r); buf.withUnsafeBytes { out.write(Data($0)) }
    } }
    try out.close()
}
