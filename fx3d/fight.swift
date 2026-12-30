// 3D 격투 (SceneKit). 표준입력 JSON → 표준출력 BGRA 장면들. 선수·경기장은 전부 직접 만든 모양.
import SceneKit
import Metal
import AppKit
import simd

struct Man: Codable { let skin: [Double]; let hair: String; let hairc: [Double]; let bulk: Double; let color: [Double] }
struct Hit: Codable { let t: Double; let who: Int; let kind: String; let land: Bool }
struct In: Codable { let men: [Man]; let hits: [Hit]; let end: String; let win: Int; let at: Double; let times: [Double]; let w: Int; let h: Int; let ss: Double }
let inp = try JSONDecoder().decode(In.self, from: FileHandle.standardInput.readDataToEndOfFile())
typealias D = SIMD3<Double>
typealias V = SCNVector3
let scene = SCNScene(), root = scene.rootNode
func rgb(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) -> NSColor { NSColor(srgbRed: r, green: g, blue: b, alpha: a) }
func col(_ c: [Double], _ k: Double = 1) -> NSColor { rgb(min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k)) }
func clamp(_ x: Double) -> Double { max(0, min(1, x)) }
func prog(_ t: Double, _ s: Double, _ d: Double) -> Double { clamp((t - s) / d) }
func smooth(_ p: Double) -> Double { let q = clamp(p); return q * q * (3 - 2 * q) }
func out3(_ p: Double) -> Double { 1 - pow(1 - clamp(p), 3) }
var seed: UInt64 = 7
func rnd(_ a: Double, _ b: Double) -> Double { seed = seed &* 6364136223846793005 &+ 1442695040888963407; return a + (b - a) * Double(seed >> 40) / Double(1 << 24) }

func canvas(_ w: Int, _ h: Int, _ f: (CGContext) -> Void) -> CGImage {
    let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    f(c); return c.makeImage()!
}
func grad(_ c: CGContext, _ cols: [NSColor], _ loc: [CGFloat], _ a: CGPoint, _ b: CGPoint) {
    c.drawLinearGradient(CGGradient(colorsSpace: nil, colors: cols.map { $0.cgColor } as CFArray, locations: loc)!, start: a, end: b, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
}
func words(_ c: CGContext, _ s: String, _ size: Double, _ color: NSColor, _ x: Double, _ y: Double) {
    let a = NSAttributedString(string: s, attributes: [.font: NSFont(name: "AppleSDGothicNeo-Heavy", size: size) ?? NSFont.boldSystemFont(ofSize: size), .foregroundColor: color])
    let l = CTLineCreateWithAttributedString(a), b = CTLineGetBoundsWithOptions(l, [])
    c.textPosition = CGPoint(x: x - b.width / 2, y: y - size * 0.35); CTLineDraw(l, c)
}
let TOON = """
#pragma arguments
float gloss;
#pragma body
float3 N = normalize(_surface.normal);
float3 L = normalize((scn_frame.viewTransform * float4(0.45, 0.80, 0.62, 0.0)).xyz);
float d = dot(N, L);
float3 c = _surface.diffuse.rgb;
float3 dark = c * float3(0.50, 0.40, 0.56);
float3 mid = c * float3(0.80, 0.74, 0.82);
float3 o = mix(dark, mid, smoothstep(-0.10, -0.07, d));
o = mix(o, c, smoothstep(0.30, 0.33, d));
float3 H = normalize(L + float3(0.0, 0.0, 1.0));
o = mix(o, min(float3(1.0), c * 1.15 + 0.22), smoothstep(0.955, 0.965, dot(N, H)) * gloss);
float rim = smoothstep(0.66, 0.70, 1.0 - abs(N.z)) * step(d, 0.15);
o = mix(o, N.x < 0.0 ? float3(1.0, 0.45, 0.30) : float3(0.40, 0.62, 1.0), rim * 0.55);
_surface.diffuse = float4(o, _surface.diffuse.a);
"""
/// 만화 음영: 빛·중간·그늘 세 단계 + 테두리 빛. emit 이 있으면 그 색 그대로
func pbr(_ c: Any, metal: Double = 0, rough: Double = 0.5, emit: NSColor? = nil) -> SCNMaterial {
    let m = SCNMaterial(); m.lightingModel = .constant; m.diffuse.contents = emit ?? c
    if emit == nil { m.shaderModifiers = [.surface: TOON]; m.setValue(NSNumber(value: rough < 0.5 ? 1.0 : 0.0), forKey: "gloss") }
    return m
}
func flat(_ c: Any) -> SCNMaterial { let m = SCNMaterial(); m.lightingModel = .constant; m.diffuse.contents = c; return m }
let INK = rgb(0.045, 0.03, 0.06)
/// 먹선: 살짝 부풀린 뒷면
func ink(_ w: Double) -> SCNMaterial {
    let m = flat(INK); m.cullMode = .front
    m.shaderModifiers = [.geometry: "#pragma arguments\nfloat wide;\n#pragma body\n_geometry.position.xyz += normalize(_geometry.normal) * wide;"]; m.setValue(NSNumber(value: w), forKey: "wide"); return m
}
let LINE = 0.0085

// ------------------------------------------------ 모양 도구
/// 세로로 이어지는 타원 단면 (y, 앞뒤 반지름, 좌우 반지름, 앞뒤 중심)
func loft(_ p: [(Double, Double, Double, Double)], _ m: SCNMaterial, seg: Int = 30, sub: Int = 6) -> SCNNode {
    func cr(_ a: Double, _ b: Double, _ c: Double, _ d: Double, _ t: Double) -> Double {
        0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
    }
    var rows = [(Double, Double, Double, Double)]()
    for i in 0..<(p.count - 1) {
        let a = p[max(0, i - 1)], b = p[i], c = p[i + 1], d = p[min(p.count - 1, i + 2)]
        for s in 0..<sub {
            let t = Double(s) / Double(sub)
            rows.append((cr(a.0, b.0, c.0, d.0, t), max(0.001, cr(a.1, b.1, c.1, d.1, t)), max(0.001, cr(a.2, b.2, c.2, d.2, t)), cr(a.3, b.3, c.3, d.3, t)))
        }
    }
    rows.append(p.last!)
    var v = [V](), n = [V](), ix = [Int32]()
    for (i, r) in rows.enumerated() {
        let a = rows[max(0, i - 1)], b = rows[min(rows.count - 1, i + 1)], dy = b.0 - a.0
        let slope = abs(dy) < 1e-9 ? 0 : ((b.1 + b.2) - (a.1 + a.2)) / 2 / dy
        for k in 0...seg {
            let q = Double(k) / Double(seg) * 2 * .pi, c = cos(q), s = sin(q)
            v.append(V(r.3 + r.1 * c, r.0, r.2 * s))
            let nn = simd_normalize(D(c / r.1 * min(r.1, r.2), -slope, s / r.2 * min(r.1, r.2))); n.append(V(nn.x, nn.y, nn.z))
        }
    }
    let up = rows.last!.0 > rows[0].0
    for i in 0..<(rows.count - 1) { for k in 0..<seg {
        let a = Int32(i * (seg + 1) + k), b = a + 1, c = a + Int32(seg + 1), d = c + 1
        ix += up ? [a, c, b, b, c, d] : [a, b, c, b, d, c]
    } }
    let g = SCNGeometry(sources: [SCNGeometrySource(vertices: v), SCNGeometrySource(normals: n)], elements: [SCNGeometryElement(indices: ix, primitiveType: .triangles)])
    g.materials = [m]; let node = SCNNode(geometry: g), o = g.copy() as! SCNGeometry; o.materials = [ink(LINE)]; node.addChildNode(SCNNode(geometry: o)); return node
}
func ball(_ r: D, _ p: D, _ m: SCNMaterial, _ rot: D = .zero, seg: Int = 28, line: Bool = false) -> SCNNode {
    let s = SCNSphere(radius: 1); s.segmentCount = seg; s.materials = [m]
    let n = SCNNode(geometry: s); n.scale = V(r.x, r.y, r.z); n.position = V(p.x, p.y, p.z); n.eulerAngles = V(rot.x, rot.y, rot.z)
    if line { let o = SCNSphere(radius: 1); o.segmentCount = seg; o.materials = [flat(INK)]; o.firstMaterial!.cullMode = .front; let k = SCNNode(geometry: o); k.scale = V(1 + LINE / r.x, 1 + LINE / r.y, 1 + LINE / r.z); n.addChildNode(k) }
    return n
}
func basis(_ x: D, _ y: D, _ z: D, _ p: D) -> simd_float4x4 {
    simd_float4x4(SIMD4<Float>(Float(x.x), Float(x.y), Float(x.z), 0), SIMD4<Float>(Float(y.x), Float(y.y), Float(y.z), 0), SIMD4<Float>(Float(z.x), Float(z.y), Float(z.z), 0), SIMD4<Float>(Float(p.x), Float(p.y), Float(p.z), 1))
}
/// 뼈: 위쪽 끝 a 에서 아래쪽 끝 b 로. 마디의 +x 가 fwd 를 향함
func bone(_ n: SCNNode, _ a: D, _ b: D, _ fwd: D) {
    let y = simd_normalize(a - b); var x = fwd - y * simd_dot(fwd, y)
    x = simd_length(x) < 1e-4 ? simd_normalize(simd_cross(y, D(0, 0, 1))) : simd_normalize(x)
    n.simdTransform = basis(x, y, simd_cross(x, y), a)
}
func ik(_ s: D, _ t: D, _ a: Double, _ b: Double, _ hint: D) -> (D, D) {
    var d = t - s; var L = simd_length(d); if L < 1e-6 { d = D(0, -1, 0); L = 1 }
    let u = d / L; L = min(a + b - 0.004, max(abs(a - b) + 0.03, L))
    let c = (a * a + L * L - b * b) / (2 * L), h = sqrt(max(0, a * a - c * c))
    var p = hint - u * simd_dot(hint, u); p = simd_length(p) < 1e-5 ? D(0, 0, 1) : simd_normalize(p)
    return (s + u * c + p * h, s + u * L)
}

// ------------------------------------------------ 자세
struct Pose {
    var pel = D(0, 0.90, 0), lh = D(0.40, 1.43, -0.11), rh = D(0.27, 1.40, 0.10), lf = D(0.27, 0.075, -0.12), rf = D(-0.27, 0.075, 0.15)
    var a = D(0.16, 0, -0.62)      // 앞 숙임, 옆 기울임, 어깨 틀기
    var hd = D(-0.05, 0, 0.35)     // 머리 끄덕임, 갸웃, 돌림(어깨 기준)
    var el = D(-0.2, -1, 0.35)     // 팔꿈치 방향 (z 는 바깥쪽)
    var kn = D(1, 0.1, 0.15)       // 무릎 방향
    var pos = D.zero               // 온몸 옮김
    var tip = D.zero               // 온몸 넘어짐 (x: 뒤로, y: 돌기)
}
func mix(_ a: Pose, _ b: Pose, _ t: Double) -> Pose {
    func m(_ x: D, _ y: D) -> D { x + (y - x) * t }
    return Pose(pel: m(a.pel, b.pel), lh: m(a.lh, b.lh), rh: m(a.rh, b.rh), lf: m(a.lf, b.lf), rf: m(a.rf, b.rf), a: m(a.a, b.a), hd: m(a.hd, b.hd), el: m(a.el, b.el), kn: m(a.kn, b.kn), pos: m(a.pos, b.pos), tip: m(a.tip, b.tip))
}
func idle(_ t: Double, _ k: Double) -> Pose {
    var p = Pose(); let b = sin(t * 7.2 + k), c = sin(t * 3.1 + k * 2)
    p.pel += D(0.02 * c, 0.016 * b, 0.012 * c); p.lh += D(0.03 * sin(t * 5 + k), 0.02 * b, 0); p.rh += D(0.012 * c, 0.022 * sin(t * 6 + k), 0)
    p.a.x += 0.03 * c; p.a.y = 0.03 * sin(t * 3.7 + k); return p
}
/// 기술마다 (준비 자세, 맞는 순간 자세)
func strike(_ kind: String, _ g: Pose) -> (Pose, Pose) {
    var a = g, b = g
    switch kind {
    case "cross":
        a.a.z = -0.85; a.rh = D(0.16, 1.40, 0.16); a.pel.x -= 0.03
        b.a = D(0.26, 0, 0.62); b.rh = D(0.98, 1.53, 0.0); b.lh = D(0.22, 1.42, -0.16); b.pel += D(0.13, -0.03, 0); b.rf.x += 0.06; b.hd.z = -0.55; b.el = D(-0.2, -0.7, 0.7)
    case "hook":
        a.a.z = -1.0; a.lh = D(0.34, 1.38, -0.40); a.el = D(-0.3, -0.2, 1)
        b.a = D(0.20, 0.06, 0.45); b.lh = D(0.80, 1.55, 0.02); b.pel += D(0.13, -0.02, 0); b.el = D(-0.3, 0.05, 1); b.hd.z = -0.4
    case "upper":
        a.pel.y -= 0.11; a.a = D(0.32, 0, -0.75); a.rh = D(0.25, 1.02, 0.14)
        b.a = D(0.02, 0, 0.55); b.rh = D(0.72, 1.60, 0.0); b.pel += D(0.18, 0.05, 0); b.hd.z = -0.5; b.el = D(0.1, -1, 0.25)
    case "high":
        a.a = D(0.10, 0, -0.9); a.rf = D(0.05, 0.45, 0.32); a.pel.x += 0.05
        b.a = D(-0.40, 0.18, 0.55); b.pel += D(0.24, 0.07, 0); b.rf = D(0.92, 1.56, 0.0); b.rh = D(-0.25, 1.05, 0.38); b.lh = D(0.22, 1.42, -0.12); b.kn = D(0.3, 0.7, 0.8); b.hd.z = -0.35; b.lf.x += 0.03
    case "body":
        a.a = D(0.10, 0, -0.85); a.rf = D(0.05, 0.35, 0.32)
        b.a = D(-0.26, 0.12, 0.5); b.pel += D(0.10, 0.03, 0); b.rf = D(0.88, 1.12, 0.0); b.rh = D(-0.18, 1.05, 0.36); b.kn = D(0.4, 0.6, 0.8); b.hd.z = -0.35
    case "low":
        a.a.z = -0.85; a.rf = D(-0.1, 0.25, 0.34)
        b.a = D(0.0, 0, 0.45); b.pel += D(0.07, 0, 0); b.rf = D(0.80, 0.42, -0.02); b.rh = D(-0.1, 1.12, 0.34); b.kn = D(0.6, 0.3, 0.8); b.hd.z = -0.3
    default: // jab
        a.lh.x -= 0.05
        b.a = D(0.20, 0, -0.98); b.lh = D(0.99, 1.52, -0.01); b.pel += D(0.10, -0.02, 0); b.lf.x += 0.08; b.hd.z = 0.75
    }
    return (a, b)
}
func fancy(_ k: String) -> (Double, Double)? { ["spin720": (1.05, 0.42), "spin": (0.62, 0.34), "super": (0.55, 0.40), "knee": (0.52, 0.40), "rise": (0.50, 0.62), "rush": (0.16, 1.15)][k] }
/// 크게 움직이는 기술. u = 맞는 순간부터 잰 시간
func trick(_ k: String, _ u: Double, _ g: Pose) -> Pose {
    let (pre, back) = fancy(k)!; var p = g, b = g
    func jump(_ from: Double, _ to: Double, _ h: Double) -> Double { let q = (u - from) / (to - from); return q <= 0 || q >= 1 ? 0 : 4 * h * q * (1 - q) }
    let out = 1 - smooth(prog(u, 0.10, back - 0.10)), inn = smooth(prog(u, -pre, 0.20))
    switch k {
    case "spin720":   // 뛰어올라 두 바퀴 돌고 후려차기
        let y = jump(-0.82, 0.36, 1.02), q = prog(u, -0.86, 0.86), kick = pow(prog(u, -0.17, 0.17), 1.5)
        b.pel = D(0, 0.90 - 0.24 * smooth(prog(u, -pre, 0.18)) * (1 - prog(u, -0.86, 0.1)), 0); b.a = D(0.10, 0, -0.55); b.hd.z = 0.2
        if y > 0 { b.pel = D(0, 0.92, 0); b.a = D(0.12, 0, -0.9 * (1 - q)); b.lh = D(0.20, 1.34, -0.16); b.rh = D(0.18, 1.30, 0.16); b.lf = D(0.16, 0.50, -0.10); b.rf = D(-0.10, 0.42, 0.20)
            var c = b; c.a = D(-0.62, 0.30, 0.5); c.rf = D(0.90, 0.80, 0.02); c.lf = D(0.02, 0.44, -0.22); c.lh = D(-0.10, 1.30, -0.50); c.rh = D(-0.45, 1.12, 0.40); c.kn = D(0.5, 0.5, 0.7); c.pel.x = 0.18; b = mix(b, c, kick * (1 - smooth(prog(u, 0.12, 0.2)))) }
        b.pos = D(-0.62 * (1 - smooth(prog(u, -0.86, 0.86))), y, 0); b.tip.y = -4 * .pi * (1 - (0.35 * q + 0.65 * smooth(q)))
    case "spin":      // 한 바퀴 돌아 뒤차기
        let q = prog(u, -0.52, 0.50), kick = pow(prog(u, -0.16, 0.16), 1.4) * (1 - smooth(prog(u, 0.10, 0.2)))
        b.a = D(0.12, 0, -0.5); var c = b; c.a = D(-0.62, 0.15, 0.3); c.pel += D(0.16, 0.05, 0); c.rf = D(0.98, 1.42, 0); c.lh = D(-0.05, 1.20, -0.40); c.rh = D(-0.35, 1.10, 0.36); c.kn = D(0.4, 0.6, 0.7); b.rf = D(0.0, 0.28, 0.22); b = mix(b, c, kick); b.tip.y = -2 * .pi * (1 - smooth(q))
    case "super":     // 날아서 주먹
        b.pos = D(-0.75 * (1 - smooth(prog(u, -0.40, 0.40))), jump(-0.42, 0.24, 0.55), 0); b.a = D(0.10, 0, -0.95); b.rh = D(-0.10, 1.45, 0.34); b.lf = D(0.22, 0.42, -0.10); b.rf = D(-0.35, 0.35, 0.12)
        var c = b; c.a = D(0.45, 0, 0.75); c.rh = D(0.98, 1.22, 0); c.lh = D(0.05, 1.20, -0.30); c.pel.x += 0.14; c.rf = D(-0.72, 0.62, 0.12); c.lf = D(-0.05, 0.40, -0.12); c.hd.z = -0.6; c.el = D(-0.2, -0.6, 0.8); b = mix(b, c, pow(prog(u, -0.13, 0.13), 1.5) * (1 - smooth(prog(u, 0.10, 0.2))))
    case "knee":      // 날아서 무릎
        b.pos = D(-0.80 * (1 - smooth(prog(u, -0.40, 0.42))), jump(-0.42, 0.30, 0.62), 0); b.a = D(0.20, 0, -0.4); b.lf = D(0.05, 0.35, -0.10); b.rf = D(-0.30, 0.35, 0.12)
        var c = b; c.a = D(-0.30, 0, 0.2); c.pel += D(0.26, 0.02, 0); c.rf = D(0.34, 0.62, 0.06); c.kn = D(1, 0.9, 0.05); c.lf = D(-0.20, 0.22, -0.12); c.lh = D(0.52, 1.36, -0.16); c.rh = D(-0.12, 1.02, 0.30); b = mix(b, c, prog(u, -0.18, 0.18) * (1 - smooth(prog(u, 0.12, 0.2))))
    case "rise":      // 돌면서 솟구치는 올려치기
        let cr = smooth(prog(u, -pre, 0.24)) * (1 - prog(u, -0.12, 0.12)); b.pel = D(0.05, 0.90 - 0.34 * cr, 0); b.a = D(0.45 * cr, 0, -0.9); b.rh = D(0.18, 0.90, 0.20)
        var c = g; c.a = D(-0.10, 0, 0.5); c.rh = D(0.40, 2.02, 0.02); c.lh = D(0.10, 1.05, -0.18); c.pel = D(0.16, 0.94, 0); c.rf = D(0.18, 0.62, 0.12); c.lf = D(-0.08, 0.20, -0.10); c.hd = D(0.4, 0, -0.3); c.el = D(0.3, -0.6, 0.4)
        b = mix(b, c, prog(u, -0.10, 0.12)); b.pos.y = jump(-0.06, 0.60, 0.95); b.tip.y = 2 * .pi * smooth(prog(u, 0.05, 0.50))
    default:          // rush: 쉴 새 없는 연타
        let f = prog(u, 0, 0.9) < 1 && u >= 0 ? u * 9.5 : 0, l = max(0, sin(f * 2 * .pi)), rr = max(0, -sin(f * 2 * .pi)), j = sin(f * 17)
        b.a = D(0.24, 0, -0.75 * l + 0.45 * rr); b.lh = g.lh + (D(0.98, 1.50 + 0.10 * j, 0.03) - g.lh) * l; b.rh = g.rh + (D(0.98, 1.48 - 0.12 * j, -0.02) - g.rh) * rr; b.pel += D(0.14, -0.03, 0); b.hd.z = -0.2
    }
    p = mix(g, b, k == "rush" ? inn * (1 - smooth(prog(u, 0.95, 0.2))) : 1); if k != "rush" { let w = u < 0 ? inn : out; var q = mix(g, b, w); q.pos = b.pos; q.tip = b.tip; p = q }
    return p
}
func bump(_ t: Double, _ up: Double, _ down: Double) -> Double { t < 0 ? 0 : t < up ? out3(t / up) : 1 - smooth((t - up) / down) }

// ------------------------------------------------ 선수: 근육 덩어리를 매끈하게 이어 붙인 몸 + 뼈대
struct Prim { let b: Int, a: D, c: D, r: D, r2: Double, cap: Bool, k: Double }
func ell(_ b: Int, _ c: D, _ r: D, _ k: Double = 0.03) -> Prim { Prim(b: b, a: c, c: c, r: r, r2: 0, cap: false, k: k) }
func cone(_ b: Int, _ a: D, _ c: D, _ r: Double, _ r2: Double, _ k: Double = 0.03) -> Prim { Prim(b: b, a: a, c: c, r: D(r, r, r), r2: r2, cap: true, k: k) }
@inline(__always) func dist(_ p: Prim, _ q: D) -> Double {
    if p.cap { let ba = p.c - p.a, pa = q - p.a, h = max(0, min(1, simd_dot(pa, ba) / simd_dot(ba, ba))); return simd_length(pa - ba * h) - (p.r.x + (p.r2 - p.r.x) * h) }
    let d = q - p.a, k0 = simd_length(d / p.r), k1 = simd_length(d / (p.r * p.r)); return k1 < 1e-9 ? -min(p.r.x, p.r.y, p.r.z) : k0 * (k0 - 1) / k1
}
@inline(__always) func smin(_ a: Double, _ b: Double, _ k: Double) -> Double { let h = max(k - abs(a - b), 0) / k; return min(a, b) - h * h * k * 0.25 }
/// 부드러운 표면 그물 (surface nets)
func surface(_ lo: D, _ hi: D, _ s: Double, _ f: @escaping (D) -> Double) -> ([D], [D], [Int32]) {
    let n = SIMD3<Int>(Int((hi.x - lo.x) / s) + 2, Int((hi.y - lo.y) / s) + 2, Int((hi.z - lo.z) / s) + 2), nx = n.x, nxy = n.x * n.y
    var g = [Float](repeating: 1, count: nxy * n.z)
    g.withUnsafeMutableBufferPointer { b in let q = b.baseAddress!
        DispatchQueue.concurrentPerform(iterations: n.z) { z in for y in 0..<n.y { var x = 0; while x < nx {
            let v = f(lo + D(Double(x), Double(y), Double(z)) * s); q[z * nxy + y * nx + x] = Float(v)
            var skip = Int(abs(v) * 0.55 / s) - 1; while skip > 0 && x + 1 < nx { x += 1; q[z * nxy + y * nx + x] = Float(v); skip -= 1 }   // 표면에서 먼 곳은 건너뜀
            x += 1 } } } }
    var id = [Int32](repeating: -1, count: g.count), v = [D](), ix = [Int32]()
    for z in 0..<(n.z - 1) { for y in 0..<(n.y - 1) { for x in 0..<(nx - 1) {
        let o = z * nxy + y * nx + x; var m = 0; var c = [Float](repeating: 0, count: 8)
        for k in 0..<8 { c[k] = g[o + (k & 1) + ((k >> 1) & 1) * nx + (k >> 2) * nxy]; if c[k] < 0 { m += 1 } }
        if m == 0 || m == 8 { continue }
        var p = D.zero, cnt = 0.0
        for a in 0..<8 { for bit in [1, 2, 4] where a & bit == 0 { let b = a | bit; if (c[a] < 0) != (c[b] < 0) { let t = Double(c[a] / (c[a] - c[b])); p += D(Double(a & 1), Double((a >> 1) & 1), Double(a >> 2)) + D(bit == 1 ? t : 0, bit == 2 ? t : 0, bit == 4 ? t : 0); cnt += 1 } } }
        id[o] = Int32(v.count); v.append(lo + (D(Double(x), Double(y), Double(z)) + p / cnt) * s)
    } } }
    for z in 1..<(n.z - 1) { for y in 1..<(n.y - 1) { for x in 1..<(nx - 1) {
        let o = z * nxy + y * nx + x, a = g[o] < 0
        for (e, u, w) in [(1, nx, nxy), (nx, nxy, 1), (nxy, 1, nx)] where (g[o + e] < 0) != a {
            let q = [id[o - u - w], id[o - w], id[o], id[o - u]]; if q.contains(-1) { continue }
            ix += a ? [q[0], q[1], q[2], q[0], q[2], q[3]] : [q[0], q[2], q[1], q[0], q[3], q[2]]
        }
    } } }
    let h = 0.0015
    let nn = v.map { p in simd_normalize(D(f(p + D(h, 0, 0)) - f(p - D(h, 0, 0)), f(p + D(0, h, 0)) - f(p - D(0, h, 0)), f(p + D(0, 0, h)) - f(p - D(0, 0, h))) + D(1e-9, 0, 0)) }
    return (v, nn, ix)
}
func build(_ s: ([D], [D], [Int32]), _ color: (Int) -> D, _ m: SCNMaterial) -> SCNGeometry {
    var c = [Float](); for i in 0..<s.0.count { let k = color(i); c += [Float(pow(k.x, 2.2)), Float(pow(k.y, 2.2)), Float(pow(k.z, 2.2)), 1] }
    let cs = SCNGeometrySource(data: c.withUnsafeBytes { Data($0) }, semantic: .color, vectorCount: s.0.count, usesFloatComponents: true, componentsPerVector: 4, bytesPerComponent: 4, dataOffset: 0, dataStride: 16)
    let g = SCNGeometry(sources: [SCNGeometrySource(vertices: s.0.map { V($0.x, $0.y, $0.z) }), SCNGeometrySource(normals: s.1.map { V($0.x, $0.y, $0.z) }), cs], elements: [SCNGeometryElement(indices: s.2, primitiveType: .triangles)])
    g.materials = [m]; return g
}
func arc(_ d: D) -> simd_quatd { let u = simd_normalize(d), f = D(0, -1, 0); return simd_dot(u, f) < -0.9995 ? simd_quatd(angle: .pi, axis: D(0, 0, 1)) : simd_quatd(from: f, to: u) }

final class Fighter {
    let root = SCNNode(), head = SCNNode()
    let bones = (0..<13).map { _ in SCNNode() }   // 0 골반 1 배 2 가슴 · 3,4 위팔 · 5,6 아래팔 · 7,8 허벅지 · 9,10 종아리 · 11,12 발
    var gl = [SCNNode](), extra = [SCNNode](); let bulk: Double, face: Double
    init(_ m: Man, face: Double, ref: Bool = false) {
        bulk = m.bulk; self.face = face
        let B = m.bulk, S = D(m.skin[0], m.skin[1], m.skin[2]), skin = pbr(NSColor.white, rough: ref ? 0.75 : 0.46); 
        for n in bones + [head] { root.addChildNode(n) }
        for _ in 0..<2 { let g = SCNNode(); gl.append(g); root.addChildNode(g) }
        // 붙이기 전 자세: 팔다리를 벌리고 섬
        var P = Pose(); P.pel = D(0, 0.93, 0); P.a = .zero; P.hd = .zero; P.lh = D(0.0, 1.00, -0.60); P.rh = D(0.0, 1.00, 0.60); P.lf = D(0, 0.075, -0.24); P.rf = D(0, 0.075, 0.24); P.el = D(-1, 0, 0); P.kn = D(1, 0, 0)
        place(P)
        var pr: [Prim] = [ell(0, D(-0.005, -0.03, 0), D(0.100, 0.115, 0.146) * B), ell(1, D(0, 0.05, 0), D(0.098, 0.24, 0.136) * B, 0.05), ell(2, D(-0.006, 0.09, 0), D(0.112, 0.235, 0.160) * B, 0.05),
            cone(2, D(-0.018, 0.236, -0.15) * B, D(-0.018, 0.236, 0.15) * B, 0.066, 0.066, 0.05), cone(2, D(-0.012, 0.27, 0), D(0.012, 0.42, 0), 0.072 * B, 0.063, 0.04)]
        for s in [-1.0, 1.0] {
            pr += [ell(0, D(-0.052, -0.055, s * 0.062) * B, D(0.072, 0.085, 0.074) * B), ell(1, D(0.018, 0.05, s * 0.088) * B, D(0.060, 0.11, 0.042) * B),
                   ell(2, D(0.056, 0.182, s * 0.080) * B, D(0.050, 0.064, 0.098) * B, 0.020), ell(2, D(-0.040, 0.115, s * 0.112) * B, D(0.062, 0.135, 0.050) * B, 0.022), cone(2, D(-0.022, 0.335, s * 0.030), D(-0.018, 0.268, s * 0.155 * B), 0.036, 0.044, 0.03)]
            for r in 0..<3 { pr.append(ell(1, D(0.082 + 0.0015 * Double(r), 0.030 + 0.064 * Double(r), s * 0.032) * B, D(0.0205, 0.037, 0.036) * B, 0.010)) }
        }
        if ref { pr = pr.filter { !(($0.k == 0.010 && $0.b == 1) || ($0.k == 0.020 && $0.b == 2)) } }
        for i in 0..<2 {
            pr += [ell(3 + i, D(0, -0.022, 0), D(0.073, 0.096, 0.069) * B, 0.026), cone(3 + i, D(0, -0.04, 0), D(0, -0.28, 0), 0.051 * B, 0.040 * B), ell(3 + i, D(0.022, -0.155, 0), D(0.042, 0.082, 0.042) * B, 0.014), ell(3 + i, D(-0.022, -0.135, 0), D(0.041, 0.095, 0.043) * B, 0.018),
                   cone(5 + i, D(0, 0, 0), D(0, -0.27, 0), 0.040 * B, 0.028), ell(5 + i, D(0.004, -0.075, 0), D(0.046, 0.092, 0.050) * B, 0.02),
                   cone(7 + i, D(0, 0, 0), D(0, -0.43, 0), 0.084 * B, 0.052 * B), ell(7 + i, D(0.026, -0.17, 0), D(0.068, 0.170, 0.076) * B, 0.02), ell(7 + i, D(-0.032, -0.20, 0), D(0.050, 0.150, 0.056) * B, 0.02),
                   cone(9 + i, D(0, 0, 0), D(0, -0.40, 0), 0.049 * B, 0.032), ell(9 + i, D(-0.026, -0.120, 0), D(0.048, 0.112, 0.053) * B, 0.02), ell(9 + i, D(0.020, 0.002, 0), D(0.036, 0.046, 0.038) * B, 0.02),
                   ell(11 + i, D(-0.004, 0, 0), D(0.036, 0.050, 0.034), 0.03), ell(11 + i, D(-0.032, -0.036, 0), D(0.036, 0.036, 0.032), 0.03), ell(11 + i, D(0.066, -0.046, 0), D(0.096, 0.027, 0.043), 0.04)]
        }
        let mats = bones.map { n -> simd_double4x4 in let f = n.simdTransform; return simd_double4x4(SIMD4<Double>(f.columns.0), SIMD4<Double>(f.columns.1), SIMD4<Double>(f.columns.2), SIMD4<Double>(f.columns.3)) }, inv = mats.map { $0.inverse }
        func local(_ p: D) -> [D] { inv.map { let q = $0 * SIMD4<Double>(p.x, p.y, p.z, 1); return D(q.x, q.y, q.z) } }
        func field(_ pr: [Prim]) -> (D) -> Double { { p in let l = local(p); var d = 1.0; for q in pr { d = smin(d, dist(q, l[q.b]), q.k) }; return d } }
        func skinned(_ s: ([D], [D], [Int32]), _ pr: [Prim], _ sharp: Double, _ color: ([D], Int) -> D, _ m: SCNMaterial, _ f: ((D) -> Double)? = nil) {
            var w = [Float](), ids = [UInt16](), cols = [D]()
            for (pi, p) in s.0.enumerated() {
                let l = local(p), ao = f.map { clamp(($0(p + s.1[pi] * 0.020) / 0.020 - 0.50) / 0.16) } ?? 1; var d = [Double](repeating: 9, count: 13); for q in pr { d[q.b] = min(d[q.b], dist(q, l[q.b])) }
                let mn = d.min()!, o = (0..<13).sorted { d[$0] < d[$1] }.prefix(4), e = o.map { exp(-(d[$0] - mn) / sharp) }, t = e.reduce(0, +)
                for (k, b) in o.enumerated() { w.append(Float(e[k] / t)); ids.append(UInt16(b)) }; cols.append(color(l, o[0]) * (0.58 + 0.42 * ao))
            }
            let g = build(s, { cols[$0] }, m), n = s.0.count, node = SCNNode(geometry: g)
            let ws = SCNGeometrySource(data: w.withUnsafeBytes { Data($0) }, semantic: .boneWeights, vectorCount: n, usesFloatComponents: true, componentsPerVector: 4, bytesPerComponent: 4, dataOffset: 0, dataStride: 16)
            let bs = SCNGeometrySource(data: ids.withUnsafeBytes { Data($0) }, semantic: .boneIndices, vectorCount: n, usesFloatComponents: false, componentsPerVector: 4, bytesPerComponent: 2, dataOffset: 0, dataStride: 8)
            node.skinner = SCNSkinner(baseGeometry: g, bones: bones, boneInverseBindTransforms: bones.map { NSValue(scnMatrix4: SCNMatrix4Invert($0.transform)) }, boneWeights: ws, boneIndices: bs)
            scene.rootNode.addChildNode(node); extra.append(node)
            let o = g.copy() as! SCNGeometry; o.materials = [ink(LINE)]; let on = SCNNode(geometry: o)
            on.skinner = SCNSkinner(baseGeometry: o, bones: bones, boneInverseBindTransforms: bones.map { NSValue(scnMatrix4: SCNMatrix4Invert($0.transform)) }, boneWeights: ws, boneIndices: bs)
            scene.rootNode.addChildNode(on); extra.append(on)
        }
        let blk = D(0.10, 0.10, 0.12), lo = D(-0.26, -0.03, -0.74), hi = D(0.26, 1.72, 0.74)
        let bf = field(pr); skinned(surface(lo, hi, 0.0075, bf), pr, 0.014, { l, b in
            if ref { return (b <= 2 && l[2].y < 0.315) || ((b == 3 || b == 4) && l[b].y > -0.17) || b >= 7 ? blk : S }
            return S }, skin, ref ? nil : bf)
        // 반바지 / 심판 바지
        var sp: [Prim] = [ell(0, D(-0.006, -0.025, 0), D(0.120, 0.130, 0.164) * B, 0.04)]
        for i in 0..<2 { sp += [ell(0, D(-0.052, -0.055, i == 0 ? -0.062 : 0.062) * B, D(0.088, 0.10, 0.088) * B, 0.04), cone(7 + i, D(0.004, 0.02, 0), D(0.006, ref ? -0.44 : -0.32, 0), 0.094 * B, (ref ? 0.072 : 0.112) * B, 0.05)] }
        let raw = field(sp), cut = ref ? -0.60 : -0.235
        let shorts = { (p: D) -> Double in let l = local(p), s = p.z < 0 ? 7 : 8; return -smin(-smin(raw(p), 9, 0.01), -max(l[0].y - 0.072, cut - l[s].y), 0.012) }
        let C = ref ? D(0.13, 0.13, 0.15) : D(m.color[0], m.color[1], m.color[2]), W = D(0.93, 0.92, 0.88), cloth = pbr(NSColor.white, rough: 0.66); cloth.isDoubleSided = true
        skinned(surface(D(-0.26, 0.40, -0.44), D(0.26, 1.08, 0.44), 0.0068, shorts), sp, 0.030, { l, b in
            if ref { return C }
            let y = b == 0 ? 0 : l[b].y, e = 0.008, st = b == 0 ? 0 : clamp((abs(l[b].z) - 0.080 * B) / 0.01) * clamp((0.026 - abs(l[b].x)) / e + 0.5)
            let k = max(clamp((l[0].y - 0.036) / e + 0.5), b == 0 ? 0 : clamp((-0.200 - y) / e + 0.5), st); return C + (W - C) * k }, cloth)
        // 장갑
        let gm = pbr(ref ? rgb(0.05, 0.05, 0.06) : col(m.color), rough: 0.42), wrap = pbr(rgb(0.93, 0.92, 0.88), rough: 0.7), hand = pbr(col(m.skin), rough: 0.5)
        for g in gl {
            g.addChildNode(loft([(0.085, 0.032, 0.033, 0), (0.04, 0.035, 0.036, 0), (0.0, 0.039, 0.041, 0)], wrap))
            g.addChildNode(ball(D(0.053, 0.060, 0.050), D(0.006, -0.022, 0), gm, line: true)); g.addChildNode(ball(D(0.032, 0.036, 0.048), D(0.030, -0.042, 0), gm, line: true)); g.addChildNode(ball(D(0.021, 0.034, 0.021), D(0.032, -0.004, 0.034), ref ? gm : hand, line: true))
        }
        // 머리
        var hp: [Prim] = [ell(0, D(-0.012, 0.035, 0), D(0.100, 0.098, 0.080)), ell(0, D(0.016, -0.030, 0), D(0.076, 0.090, 0.066), 0.04), ell(0, D(0.030, -0.082, 0), D(0.054, 0.034, 0.050), 0.03), ell(0, D(0.070, -0.100, 0), D(0.020, 0.018, 0.024), 0.02),
            cone(0, D(0.088, 0.024, 0), D(0.106, -0.022, 0), 0.008, 0.014, 0.012), ell(0, D(0.098, -0.028, 0), D(0.014, 0.010, 0.020), 0.008), ell(0, D(0.084, -0.058, 0), D(0.012, 0.0065, 0.025), 0.006), ell(0, D(0.083, -0.071, 0), D(0.012, 0.0070, 0.022), 0.006)]
        for s in [-1.0, 1.0] { hp += [cone(0, D(0.087, 0.032, s * 0.014), D(0.070, 0.034, s * 0.056), 0.012, 0.011, 0.02), ell(0, D(0.056, -0.022, s * 0.046), D(0.028, 0.022, 0.020), 0.02), ell(0, D(-0.006, -0.002, s * 0.083), D(0.021, 0.032, 0.010), 0.008), ell(0, D(0.002, -0.075, s * 0.046), D(0.035, 0.024, 0.016), 0.02)] }
        let hf = { (p: D) -> Double in var d = 1.0; for q in hp { d = smin(d, dist(q, p), q.k) }; for s in [-1.0, 1.0] { let e = simd_length((p - D(0.097, 0.011, s * 0.033)) / D(1, 0.75, 1.25)) - 0.0150; d = -smin(-d, e, 0.012) }; return d }
        let beard = ["bun", "bald"].contains(m.hair) && !ref, H = D(m.hairc[0], m.hairc[1], m.hairc[2]), hs = surface(D(-0.15, -0.16, -0.13), D(0.16, 0.17, 0.13), 0.0042, hf), inner = SCNNode(); inner.scale = V(1.07, 1.07, 1.07); head.addChildNode(inner)
        let hg = build(hs, { i in let p = hs.0[i]
            if abs(p.y + 0.0645) < 0.0125 && p.x > 0.083 && abs(p.z) < 0.024 { return S * D(0.82, 0.56, 0.54) }
            if beard && p.y < -0.040 + 0.5 * max(0, 0.02 - p.x) && p.x > -0.02 { return H * 0.75 + S * 0.25 }
            if ["mohawk", "short", "curly"].contains(m.hair) && p.y > 0.055 - 0.6 * min(0.05, max(-0.05, 0.045 - p.x)) && p.x < 0.080 { return m.hair == "mohawk" ? S * 0.74 : H * 0.62 + S * 0.38 }
            return S }, skin); inner.addChildNode(SCNNode(geometry: hg)); let ho = hg.copy() as! SCNGeometry; ho.materials = [ink(LINE * 0.8)]; inner.addChildNode(SCNNode(geometry: ho))
        let hc = pbr(col(m.hairc), rough: 0.6), white = pbr(rgb(0.90, 0.89, 0.86), rough: 0.12), black = pbr(rgb(0.05, 0.03, 0.02), rough: 0.08)
        for s in [-1.0, 1.0] {
            inner.addChildNode(ball(D(0.0165, 0.0150, 0.0190), D(0.0760, 0.0095, s * 0.0335), white)); inner.addChildNode(ball(D(0.0040, 0.0085, 0.0075), D(0.0905, 0.0090, s * 0.0315), black))
            inner.addChildNode(ball(D(0.0165, 0.0085, 0.0175), D(0.0755, 0.0205, s * 0.0325), pbr(col(m.skin, 0.88), rough: 0.5), D(0, 0, -0.15)))    // 윗눈꺼풀
            inner.addChildNode(ball(D(0.009, 0.0072, 0.024), D(0.0925, 0.0370, s * 0.035), hc, D(s * -0.34, s * 0.42, 0)))
        }
        switch ref ? "short" : m.hair {
        case "mohawk": for k in 0..<17 { let q = 0.35 + 0.142 * Double(k); inner.addChildNode(ball(D(0.022, 0.034, 0.013), D(-0.012 + 0.106 * cos(q), 0.036 + 0.106 * sin(q), 0), hc, D(0, 0, q - .pi / 2 - 0.25), seg: 14, line: true)) }
        case "bun": inner.addChildNode(ball(D(0.100, 0.100, 0.086), D(-0.022, 0.043, 0), hc, line: true)); inner.addChildNode(ball(D(0.034, 0.034, 0.034), D(-0.092, 0.120, 0), hc, line: true))
        case "bald": break
        case "curly": for _ in 0..<150 { let a = rnd(0, 6.28), e = rnd(0.02, 1.5), x = cos(a) * cos(e); if x > 0.50 && e < 0.72 { continue }; let r = rnd(0.015, 0.023); inner.addChildNode(ball(D(r, r, r), D(-0.016 + 0.098 * x, 0.038 + 0.098 * sin(e), 0.080 * sin(a) * cos(e)), hc, seg: 10)) }
        default: inner.addChildNode(ball(D(0.0985, 0.0985, 0.0835), D(-0.020, 0.041, 0), hc, line: true)); inner.addChildNode(ball(D(0.052, 0.024, 0.060), D(0.030, 0.122, 0), hc, D(0, 0, -0.30), line: true))
        }
    }
    func set(_ p: Pose, at x: D) {   // 뒤꿈치를 축으로 넘어짐
        let yaw = (face > 0 ? 0 : Double.pi) + p.tip.y, qy = simd_quatd(angle: yaw, axis: D(0, 1, 0)), q = qy * simd_quatd(angle: p.tip.x, axis: D(0, 0, 1))
        let pv = D(-0.30, 0, 0) * min(1, abs(p.tip.x)), o = x + qy.act(p.pos + pv) - q.act(pv), m = simd_double3x3(q)
        root.simdTransform = basis(m.columns.0, m.columns.1, m.columns.2, o); place(p)
    }
    private func place(_ p: Pose) {
        func rot(_ tw: Double, _ k: Double) -> simd_quatd { simd_quatd(angle: -p.a.x * k, axis: D(0, 0, 1)) * simd_quatd(angle: p.a.y * k, axis: D(1, 0, 0)) * simd_quatd(angle: tw, axis: D(0, 1, 0)) }
        func put(_ n: SCNNode, _ q: simd_quatd, _ p: D) { let m = simd_double3x3(q); n.simdTransform = basis(m.columns.0, m.columns.1, m.columns.2, p) }
        let qh = rot(p.a.z * 0.30, 0.25), qb = rot(p.a.z * 0.62, 0.65), qc = rot(p.a.z, 1.0), c0 = p.pel + qb.act(D(0, 0.235, 0))
        put(bones[0], qh, p.pel); put(bones[1], qb, p.pel); put(bones[2], qc, c0)
        let qd = qc * simd_quatd(angle: p.hd.z, axis: D(0, 1, 0)) * simd_quatd(angle: p.hd.y, axis: D(1, 0, 0)) * simd_quatd(angle: p.hd.x + p.a.x * 0.6, axis: D(0, 0, 1))
        put(head, qd, c0 + qc.act(D(0.004, 0.385, 0)) + qd.act(D(0.022, 0.112, 0)))
        for (i, s) in [-1.0, 1.0].enumerated() {
            let S = c0 + qc.act(D(0, 0.248, s * 0.200 * bulk)), T = i == 0 ? p.lh : p.rh, e = ik(S, T, 0.285, 0.315, D(p.el.x, p.el.y, p.el.z * s)), f = simd_normalize(e.1 - e.0)
            let qu = qc * arc(qc.inverse.act(e.0 - S)), qf = qu * arc(qu.inverse.act(f)); put(bones[3 + i], qu, S); put(bones[5 + i], qf, e.0); bone(gl[i], e.1, e.1 + f * 0.1, D(0, 1, 0))
            let H = p.pel + qh.act(D(0, -0.045, s * 0.088 * bulk)), F = i == 0 ? p.lf : p.rf, k = ik(H, F, 0.435, 0.415, D(p.kn.x, p.kn.y, p.kn.z * s))
            let qt = qh * arc(qh.inverse.act(k.0 - H)), qs = qt * arc(qt.inverse.act(k.1 - k.0)); put(bones[7 + i], qt, H); put(bones[9 + i], qs, k.0)
            let front = simd_normalize(k.0 - (H + k.1) / 2 + D(0.05, 0, 0)), up = simd_normalize(k.0 - k.1), lift = clamp((F.y - 0.12) / 0.2)
            let fx = simd_normalize(simd_normalize(D(1, 0, s * 0.35)) * (1 - lift) + (front * 0.75 - up * 0.65) * lift)
            let fz = simd_normalize(simd_cross(fx, D(0, 1, 0) * (1 - lift) + up * lift + front * 0.3 * lift)); bones[11 + i].simdTransform = basis(fx, simd_cross(fz, fx), fz, k.1)
        }
    }
}

// ------------------------------------------------ 경기장
scene.background.contents = rgb(0.008, 0.008, 0.02)
let R = 4.3
let mat = canvas(2048, 2048) { c in
    c.setFillColor(rgb(0.86, 0.84, 0.80).cgColor); c.fill(CGRect(x: 0, y: 0, width: 2048, height: 2048))
    for _ in 0..<2600 { c.setFillColor(rgb(0.35, 0.33, 0.32, rnd(0.015, 0.06)).cgColor); let s = rnd(4, 46); c.fillEllipse(in: CGRect(x: rnd(0, 2048), y: rnd(0, 2048), width: s, height: s * rnd(0.3, 1))) }
    c.setStrokeColor(rgb(0.80, 0.30, 0.06).cgColor); c.setLineWidth(26); c.strokeEllipse(in: CGRect(x: 420, y: 420, width: 1208, height: 1208))
    c.setLineWidth(8); c.setStrokeColor(rgb(0.12, 0.12, 0.16).cgColor); c.strokeEllipse(in: CGRect(x: 386, y: 386, width: 1276, height: 1276))
    c.setFillColor(rgb(0.80, 0.30, 0.06, 0.30).cgColor)   // 한라산
    c.move(to: CGPoint(x: 640, y: 1090)); for (x, y) in [(860, 1200), (940, 1310), (985, 1290), (1040, 1290), (1090, 1312), (1180, 1200), (1408, 1090)] { c.addLine(to: CGPoint(x: Double(x), y: Double(y))) }; c.fillPath()
    words(c, "제주 파이트 나이트", 122, rgb(0.80, 0.26, 0.05), 1024, 980); words(c, "JEJU FIGHT NIGHT", 62, rgb(0.14, 0.14, 0.18), 1024, 868)
}
let ring = SCNCylinder(radius: R, height: 0.5); ring.radialSegmentCount = 96
ring.materials = [pbr(rgb(0.03, 0.03, 0.05), rough: 0.4), pbr(rgb(0.1, 0.1, 0.12)), pbr(rgb(0, 0, 0))]
let rg = SCNNode(geometry: ring); rg.position.y = -0.25; rg.castsShadow = false; root.addChildNode(rg)
let top = SCNPlane(width: R * 2, height: R * 2); top.cornerRadius = R; top.cornerSegmentCount = 48; top.materials = [flat(mat)]
let tp = SCNNode(geometry: top); tp.eulerAngles.x = -.pi / 2; tp.position.y = 0.003; tp.castsShadow = false; root.addChildNode(tp)
let mesh = canvas(256, 256) { c in   // 철망
    c.clear(CGRect(x: 0, y: 0, width: 256, height: 256)); c.setStrokeColor(rgb(0.05, 0.05, 0.06).cgColor); c.setLineWidth(9)
    for k in stride(from: -256.0, through: 512, by: 128) { c.move(to: CGPoint(x: k, y: 0)); c.addLine(to: CGPoint(x: k + 256, y: 256)); c.move(to: CGPoint(x: k + 256, y: 0)); c.addLine(to: CGPoint(x: k, y: 256)) }
    c.strokePath()
}
let tube = SCNTube(innerRadius: R - 0.02, outerRadius: R - 0.01, height: 1.75); tube.radialSegmentCount = 96
let mm = flat(mesh); mm.isDoubleSided = true; mm.diffuse.contentsTransform = SCNMatrix4MakeScale(84, 5.4, 1); mm.diffuse.wrapS = .repeat; mm.diffuse.wrapT = .repeat; mm.diffuse.mipFilter = .linear; mm.transparencyMode = .aOne
tube.materials = [mm]; let tn = SCNNode(geometry: tube); tn.position.y = 0.95; tn.castsShadow = false; root.addChildNode(tn)
for (y, r, c) in [(1.86, 0.065, rgb(0.62, 0.10, 0.06)), (0.06, 0.075, rgb(0.03, 0.03, 0.05))] { let t = SCNTorus(ringRadius: R, pipeRadius: r); t.ringSegmentCount = 120; t.materials = [pbr(c, rough: 0.35)]; let n = SCNNode(geometry: t); n.position.y = y; root.addChildNode(n) }
for k in 0..<12 {
    let a = Double(k) / 12 * 2 * .pi + 0.26, g = SCNCapsule(capRadius: 0.085, height: 2.15); g.materials = [pbr(k % 2 == 0 ? rgb(0.55, 0.08, 0.05) : rgb(0.05, 0.10, 0.42), rough: 0.35)]
    let n = SCNNode(geometry: g); n.position = V(cos(a) * R, 0.92, sin(a) * R); root.addChildNode(n)
}
let crowd = canvas(4096, 640) { c in
    grad(c, [rgb(0.03, 0.028, 0.06), rgb(0.022, 0.02, 0.055), rgb(0.004, 0.004, 0.012)], [0, 0.5, 1], .zero, CGPoint(x: 0, y: 640))
    for row in (0..<9).reversed() {
        let y = 6 + Double(row) * 46, s = 46 - Double(row) * 2.4, l = 0.74 - Double(row) * 0.055
        for k in 0..<Int(4096 / (s * 0.92)) {
            let x = Double(k) * s * 0.92 + rnd(-6, 6), u = rnd(0.4, 1) * l, w = rnd(0, 1), dy = rnd(-5, 7)
            c.setFillColor(rgb(u * (0.35 + 0.5 * w), u * 0.38, u * (0.95 - 0.5 * w)).cgColor)
            c.fillEllipse(in: CGRect(x: x - s * 0.44, y: y - s * 0.75 + dy, width: s * 0.88, height: s * 1.1)); c.setFillColor(rgb(u * 0.95, u * 0.68, u * 0.62).cgColor); c.fillEllipse(in: CGRect(x: x - s * 0.19, y: y + s * 0.26 + dy, width: s * 0.38, height: s * 0.46))
            if rnd(0, 1) < 0.045 { c.saveGState(); c.setShadow(offset: .zero, blur: 14, color: rgb(0.8, 0.9, 1).cgColor); c.setFillColor(rgb(0.95, 0.98, 1).cgColor); c.fillEllipse(in: CGRect(x: x + s * 0.2, y: y + s * 0.8 + dy, width: 6, height: 8)); c.restoreGState() }
        }
    }
}
let wall = SCNTube(innerRadius: 11.4, outerRadius: 11.5, height: 6.2); wall.radialSegmentCount = 96
let wm = SCNMaterial(); wm.lightingModel = .constant; wm.diffuse.contents = crowd; wm.diffuse.contentsTransform = SCNMatrix4MakeScale(2, 1, 1); wm.diffuse.wrapS = .repeat; wm.isDoubleSided = true
wall.materials = [wm]; let wn = SCNNode(geometry: wall); wn.position.y = 2.2; wn.castsShadow = false; root.addChildNode(wn)

let shT = canvas(128, 128) { c in c.setFillColor(rgb(0.10, 0.06, 0.16, 0.55).cgColor); c.fillEllipse(in: CGRect(x: 4, y: 4, width: 120, height: 120)) }
let shades = (0..<3).map { _ -> SCNNode in let p = SCNPlane(width: 1, height: 1); let m = flat(shT); m.writesToDepthBuffer = false; p.materials = [m]; let n = SCNNode(geometry: p), h = SCNNode(); n.eulerAngles.x = -.pi / 2; h.addChildNode(n); root.addChildNode(h); return h }
func shade(_ k: Int, _ f: Fighter) { let a = f.bones[0].presentation.worldPosition, b = f.head.presentation.worldPosition, q = 1 - 0.45 * clamp((Double(a.y) - 0.9) / 1.0)
    shades[k].position = V((a.x + b.x) / 2, 0.008, (a.z + b.z) / 2); shades[k].scale = V((0.95 + 1.1 * Double(abs(b.x - a.x))) * q, 1, 0.62 * q) }
let beamTex = canvas(256, 256) { c in   // 가장자리가 부드러운 빛줄기
    for y in 0..<256 { let v = Double(y) / 255, w = 10 + 104 * (1 - v), a = 0.34 * pow(v, 1.5)
        for x in 0..<256 { let d = abs(Double(x) - 127.5) / w; if d < 1 { let k = a * pow(1 - d * d, 2); c.setFillColor(rgb(1, 1, 1, k).cgColor); c.fill(CGRect(x: x, y: y, width: 1, height: 1)) } } }
}
var beams = [SCNNode]()
for k in 0..<10 {
    let a = Double(k) / 10 * 2 * .pi + 0.2, g = SCNPlane(width: 3.4, height: 7.5), m = SCNMaterial(), tint = [rgb(1, 0.35, 0.25), rgb(0.35, 0.5, 1), rgb(1, 0.8, 0.5)][k % 3]; m.lightingModel = .constant; m.diffuse.contents = beamTex; m.multiply.contents = tint; m.blendMode = .add; m.isDoubleSided = true; m.writesToDepthBuffer = false; g.materials = [m]
    let n = SCNNode(geometry: g), h = SCNNode(), y = SCNNode(); n.position.y = -3.7; n.castsShadow = false; h.addChildNode(n); y.position = V(cos(a) * 8.6, 5.6, sin(a) * 8.6); y.eulerAngles.y = CGFloat(-a - .pi / 2); y.addChildNode(h); root.addChildNode(y); beams.append(h)
    let lamp = SCNSphere(radius: 0.13); lamp.materials = [pbr(NSColor.black, rough: 1, emit: tint.blended(withFraction: 0.5, of: .white))]; let ln = SCNNode(geometry: lamp); ln.position = y.position; ln.castsShadow = false; root.addChildNode(ln)
}
let neon = SCNTorus(ringRadius: R - 0.16, pipeRadius: 0.022); neon.ringSegmentCount = 120; let neonM = flat(rgb(1, 0.72, 0.2)); neon.materials = [neonM]; let nn0 = SCNNode(geometry: neon); nn0.position.y = 0.03; nn0.castsShadow = false; root.addChildNode(nn0)
let glowT = canvas(64, 64) { c in for i in 0..<32 { let q = Double(i) / 31; c.setFillColor(rgb(1, 1, 1, 0.004 + 0.9 * pow(q, 9)).cgColor); let r = 32 * (1 - q); c.fillEllipse(in: CGRect(x: 32 - r, y: 32 - r, width: 2 * r, height: 2 * r)) } }
let pops = (0..<110).map { _ -> SCNNode in let p = SCNPlane(width: 0.44, height: 0.44), m = flat(glowT); m.blendMode = .add; m.writesToDepthBuffer = false; p.materials = [m]; let n = SCNNode(geometry: p), a = rnd(0, 6.283); n.position = V(cos(a) * 10.9, rnd(0.6, 4.4), sin(a) * 10.9); n.constraints = [SCNBillboardConstraint()]; n.castsShadow = false; root.addChildNode(n); return n }
func flash(_ t: Double, _ p: Double) { let f = Int(t * 15); for (k, n) in pops.enumerated() { let h = UInt64(bitPattern: Int64(f &* 7919 &+ k &* 104729)) &* 0x9E3779B97F4A7C15; n.isHidden = Double(h >> 44) / Double(1 << 20) > p } }
let A = Fighter(inp.men[0], face: 1), B = Fighter(inp.men[1], face: -1)
let judge = Fighter(Man(skin: [0.80, 0.58, 0.45], hair: "short", hairc: [0.06, 0.05, 0.05], bulk: 1.0, color: [0, 0, 0]), face: 1, ref: true)
for f in [A, B, judge] { root.addChildNode(f.root) }
// 땀방울
let dg = SCNSphere(radius: 1); dg.segmentCount = 8; dg.materials = [flat(rgb(0.95, 0.98, 1))]
struct Drop { let n: SCNNode, h: Int, v: D, s: Double }
var drops = [Drop]()
for (k, h) in inp.hits.enumerated() where h.land { for _ in 0..<(h.t >= inp.at - 0.01 ? 90 : 24) { let n = SCNNode(geometry: dg); n.castsShadow = false; root.addChildNode(n); drops.append(Drop(n: n, h: k, v: D(rnd(0.2, 3.4), rnd(-0.3, 2.9), rnd(-1.5, 1.5)), s: rnd(0.008, 0.022))) } }

// ------------------------------------------------ 장면
let GAP = 0.56, loser = 1 - inp.win
func height(_ k: String) -> Double { k == "low" ? 0.45 : k == "body" ? 1.12 : 1.60 }
func fight(_ i: Int, _ t: Double) -> Pose {
    let g = idle(t, Double(i) * 1.9); var p = g
    let intro = 1 - smooth(prog(t, 0.9, 0.7)); p.pos.x -= 0.75 * intro
    p.pos.x += 0.05 * sin(t * 1.9 + Double(i) * 2)
    for h in inp.hits where h.who == i {
        let u = t - h.t
        if let f = fancy(h.kind) { if u > -f.0 && u < f.1 { let x = p.pos; p = trick(h.kind, u, g); p.pos += x }; continue }
        let kick = ["high", "body", "low"].contains(h.kind), pre = kick ? 0.30 : 0.20, back = kick ? 0.36 : 0.26
        if u < -pre || u > back + 0.06 { continue }
        let (a, b) = strike(h.kind, g)
        var from = p; from.pos = .zero
        p = u < -pre * 0.45 ? mix(from, a, smooth((u + pre) / (pre * 0.55))) : u < 0 ? mix(a, b, pow((u + pre * 0.45) / (pre * 0.45), 1.6)) : u < 0.06 ? b : mix(b, g, smooth((u - 0.06) / back))
        p.pos.x += 0.05 * sin(t * 1.9 + Double(i) * 2)
    }
    for h in inp.hits where h.who != i {
        let u = t - h.t; if u < -0.12 || u > (h.kind == "rush" ? 1.5 : 0.7) { continue }
        if h.kind == "rush" && h.land && u >= 0 { let k = u < 0.95 ? 1.0 : 1 - smooth((u - 0.95) / 0.4), v = sin(u * 60); p.a.x -= (0.24 + 0.10 * v) * k; p.hd = p.hd + D(0.30 + 0.25 * v, 0.2 * v, 0.55 * sin(u * 37)) * k; p.pel.x -= 0.10 * k; continue }
        if h.land {
            let k = bump(u, 0.06, 0.45)
            if h.kind == "body" { p.a.x += 0.42 * k; p.pel.x -= 0.10 * k; p.pel.y -= 0.05 * k; p.rh = p.rh + (D(0.2, 1.12, 0.05) - p.rh) * k } else if h.kind == "low" { p.pel.y -= 0.09 * k; p.a.y -= 0.16 * k; p.lf.x -= 0.10 * k } else {
                p.a.x -= 0.36 * k; p.hd.x += (h.kind == "upper" ? 0.75 : 0.42) * k; p.hd.z += (h.kind == "hook" || h.kind == "high" ? 0.75 : -0.35) * k; p.pel.x -= 0.09 * k; p.lh.y -= 0.12 * k; p.rh.y -= 0.10 * k }
        } else {   // 막거나 피함
            let k = u < 0 ? smooth((u + 0.12) / 0.12) : 1 - smooth(u / 0.35)
            if ["cross", "jab"].contains(h.kind) { p.a.y += 0.42 * k; p.pel.z += 0.07 * k; p.pel.y -= 0.07 * k } else if h.kind == "low" { p.lf.y += 0.28 * k; p.lf.x += 0.08 * k } else { p.lh = p.lh + (D(0.22, 1.58, -0.13) - p.lh) * k; p.rh = p.rh + (D(0.20, 1.58, 0.13) - p.rh) * k; p.a.x -= 0.10 * k }
        }
    }
    return p
}
func cheer(_ t: Double, _ g: Pose) -> Pose {
    var p = g; let j = abs(sin(t * 5.2)); p.pel = D(0, 0.93 + 0.08 * j, 0); p.a = D(-0.14, 0, 0); p.hd = D(0.22, 0, 0)
    p.lh = D(0.12, 1.96 + 0.09 * j, -0.36); p.rh = D(0.12, 1.96 + 0.09 * j, 0.36); p.el = D(0.1, 0, 1); p.lf = D(0.05, 0.075 + 0.05 * j, -0.17); p.rf = D(-0.05, 0.075 + 0.05 * j, 0.17); return p
}
let ref0 = { () -> Pose in var p = Pose(); p.pel = D(0, 0.93, 0); p.a = D(0.12, 0, 0); p.lh = D(0.30, 1.10, -0.22); p.rh = D(0.30, 1.10, 0.22); p.lf = D(0.05, 0.075, -0.15); p.rf = D(-0.05, 0.075, 0.15); p.hd = D(0, 0, 0); return p }()
let cam = SCNCamera(); cam.fieldOfView = 34; cam.wantsHDR = false; cam.zNear = 0.08; cam.zFar = 60
let cn = SCNNode(); cn.camera = cam; root.addChildNode(cn)
func pose(_ t: Double) {
    let F = [A, B], T = inp.at, u = t - T, w = Double(inp.win == 0 ? 1 : -1)
    for (k, b) in beams.enumerated() { b.eulerAngles.z = CGFloat(0.45 * sin(t * 0.9 + Double(k) * 1.7)) }
    var eye = D(0, 1.55, 5.0), look = D(0, 1.10, 0), air = 0.0, fov = 34.0
    let cut = inp.end != "KO" && u >= 0
    if !cut {
        for i in 0...1 {
            var p = fight(i, t); let x = D((i == 0 ? -1 : 1) * GAP, 0, 0)
            if u >= 0 {
                if i == loser {   // 쓰러짐
                    var q = p; q.lh = D(0.10, 1.30, -0.50); q.rh = D(0.05, 1.42, 0.50); q.el = D(-0.2, 0.1, 1); q.a = D(-0.22, 0.05, 0.12); q.hd = D(0.35, 0.15, 0.4); q.pel = D(-0.02, 0.88, 0); q.lf = D(0.22, 0.10, -0.17); q.rf = D(-0.02, 0.075, 0.19); q.kn = D(1, 0.1, 0.5)
                    p = mix(p, q, smooth(prog(u, 0.05, 0.45)))
                    let f = prog(u, 0.0, 0.85), land = u - 0.85
                    p.tip.x = 1.50 * out3(f) + (land > 0 ? 0.10 * exp(-land * 6) * sin(land * 17) : 0); p.pos.x -= 1.15 * smooth(prog(u, 0.0, 1.05)); p.pos.y += 0.115 * f + 1.05 * 4 * f * (1 - f) + (land > 0 ? 0.16 * exp(-land * 5) * abs(sin(land * 9)) : 0)
                } else if u > 0.55 { p = mix(p, cheer(t, p), smooth(prog(u, 0.75, 0.40))); p.pos.x -= 0.20 * smooth(prog(u, 0.8, 0.7)); p.tip.y = -0.95 * w * smooth(prog(u, 0.8, 0.6)) * w }
            }
            if i == inp.win || u < 0 { air = max(air, p.pos.y) }; F[i].set(p, at: x)
        }
        var r = ref0; r.pel.y -= 0.03; r.lh.y += 0.03 * sin(t * 3); var rx = D(-w * 2.0 + 0.25 * sin(t * 0.8), 0, -2.2)
        if u > 0.6 { let k = smooth(prog(u, 0.6, 0.6)); rx = rx + (D(w * 2.35, 0, -0.80) - rx) * k; r = mix(r, { var q = ref0; q.a = D(0.55, 0, 0); q.pel.y = 0.74; q.lh = D(0.42, 1.28 + 0.12 * sin(t * 13), -0.30); q.rh = D(0.42, 1.28 - 0.12 * sin(t * 13), 0.30); return q }(), k) }
        r.tip.y = -.pi / 2; judge.set(r, at: rx)
        let a0 = -0.62 * (1 - smooth(prog(t, 0, 2.0))) + 0.34 * sin(t * 0.95 + 0.4) * smooth(prog(t, 1.2, 1.0)) * (1 - smooth(prog(t, T - 0.9, 0.5))), d0 = 3.95 - 0.35 * smooth(prog(t, 0.2, 1.7))
        eye = D(sin(a0) * d0, 1.42 + 0.35 * (1 - smooth(prog(t, 0, 1.8))), cos(a0) * d0); look = D(0, 1.13 + 0.52 * air, 0); eye.y += 0.10 * air; fov += 15 * air + 9 * (1 - smooth(prog(t, 0.2, 1.5)))
        if u > -0.35 { let z = smooth(prog(u, -0.30, 0.30)) * (1 - smooth(prog(u, 0.06, 0.3))), e = smooth(prog(u, 0.03, 0.55))
            eye += (D(w * 0.30, 1.30 + 0.3 * air, 3.1) - eye) * z * 0.8; look += (D(w * 0.10, 1.42 + 0.35 * air, 0) - look) * z * 0.8
            eye += (D(w * 0.75, 1.45, 4.0) - eye) * e; look += (D(w * 1.10, 1.02 + 0.2 * air, 0) - look) * e; fov += (47 - fov) * e }
        for h in inp.hits where h.land && h.t < T - 0.01 { let v = t - h.t; if v > -0.10 && v < 0.5 { let k = smooth((v + 0.10) / 0.10) * (1 - smooth(v / 0.5)); fov -= 4.5 * k } }
        var sk = 0.0; for h in inp.hits where h.land { let v = t - h.t; if v >= 0 { sk += (h.t >= T - 0.01 ? 0.10 : 0.028) * exp(-v * 11) * sin(v * 75) } }
        eye.y += sk; look.y += sk * 0.8; look.x += sk * 0.5
    } else if inp.end == "SUB" {   // 뒤에서 목 조르기: 앉은 채로
        let s = u * 8.5, tap = max(0, sin(u * 21)) * (u > 0.7 ? 1 : 0), sq = 0.012 * sin(s)
        var a = Pose(); a.pel = D(-0.26, 0.15, 0); a.a = D(-0.24 + sq, 0, 0); a.hd = D(-0.12, 0.28, 0.1); a.lh = D(0.055, 0.665, 0.13); a.rh = D(-0.02, 0.72, -0.12); a.el = D(0.9, -0.55, 0.75); a.lf = D(0.46, 0.20, -0.17); a.rf = D(0.46, 0.20, 0.17); a.kn = D(0, 0.8, 0.9)
        var b = Pose(); b.pel = D(0.03, 0.13, 0); b.a = D(-0.34 - sq, 0, 0); b.hd = D(0.30 + 3 * sq, -0.18, 0); b.lh = D(0.14, 0.60, -0.10); b.rh = D(0.24, 0.52 + 0.17 * tap, 0.17); b.el = D(0.3, -0.7, 0.8); b.lf = D(0.76 + 0.04 * sin(u * 6), 0.075, -0.22); b.rf = D(0.70 - 0.05 * sin(u * 6), 0.075, 0.23); b.kn = D(0.1, 1, 0.25)
        let k = Double(inp.win == 0 ? 1 : -1), flip = F[inp.win].face
        a.tip.y = -0.30 * 1; b.tip.y = -0.30 + (F[loser].face == flip ? 0 : .pi)
        F[inp.win].set(a, at: .zero); F[loser].set(b, at: .zero)
        var r = ref0; r.a = D(0.62, 0, 0); r.pel.y = 0.70; r.lh = D(0.40, 1.02, -0.22); r.rh = D(0.44, 1.02 + 0.1 * sin(u * 12) * (u > 1.2 ? 1 : 0), 0.22); r.tip.y = -.pi / 2 - 0.35 * k; judge.set(r, at: D(k * 0.75, 0, -0.95))
        let q = 0.42 * k - 0.35 * k * smooth(prog(u, 0, 3.2)), d = 3.15 - 0.45 * smooth(prog(u, 0, 1.6)); eye = D(sin(q) * d, 0.98, cos(q) * d); look = D(0.08 * k, 0.72, 0); fov = 40
    } else {   // 판정: 심판이 승자의 팔을 들어 줌
        let up = out3(prog(u, 0.55, 0.35))
        var r = ref0; r.a = D(0, 0, 0); r.pel.y = 0.93; r.tip.y = -.pi / 2; r.lh = D(0.16, 0.95, -0.42); r.rh = D(0.16, 0.95, 0.42); r.el = D(-0.2, 0, 1)
        let side = inp.win == 0 ? 1.0 : -1.0   // 심판이 카메라를 볼 때 화면 왼쪽 = 심판의 오른손
        let hand = D(0.05, 0.98 + 0.98 * up, side * 0.42); if side > 0 { r.rh = hand } else { r.lh = hand }; judge.set(r, at: .zero)
        for i in 0...1 {
            var p = Pose(); let s = i == 0 ? -1.0 : 1.0; p.pel = D(0, 0.92 + 0.006 * sin(t * 4 + s), 0); p.a = D(0.02, 0, 0); p.hd = D(-0.05, 0, 0); p.lf = D(0.02, 0.075, -0.15); p.rf = D(-0.02, 0.075, 0.15); p.lh = D(0.10, 0.86, -0.30); p.rh = D(0.10, 0.86, 0.30); p.el = D(-0.6, 0, 0.6)
            p.tip.y = (F[i].face > 0 ? -.pi / 2 : .pi / 2)
            // 심판 쪽 손: 화면 왼쪽 선수는 왼손, 오른쪽 선수는 오른손
            let raised = D(0.08, 0.98 + 0.92 * up, i == 0 ? -0.34 : 0.34)
            if i == inp.win { if i == 0 { p.lh = raised; p.rh = D(0.14, 0.90 + 1.0 * up * prog(u, 0.9, 0.3), 0.36) } else { p.rh = raised; p.lh = D(0.14, 0.90 + 1.0 * up * prog(u, 0.9, 0.3), -0.36) }; p.hd.x = 0.20 * up; p.a.x = -0.10 * up; p.el = D(0, -0.2, 1); p.pel.y += 0.03 * up * abs(sin(u * 5)) } else { p.hd.x = -0.40 * up; p.a.x = 0.12 * up }
            F[i].set(p, at: D(s * 0.80, 0, 0.02))
        }
        let q = -0.30 + 0.34 * smooth(prog(u, 0, 2.6)), d = 4.05 - 0.15 * smooth(prog(u, 0, 1.4)); eye = D(sin(q) * d, 1.35, cos(q) * d); look = D(0, 1.30, 0); fov = 41
    }
    shade(0, A); shade(1, B); shade(2, judge)
    for d in drops {
        let h = inp.hits[d.h], v = t - h.t; d.n.isHidden = v < 0 || v > 0.75 || cut; if d.n.isHidden { continue }
        let s = h.who == 0 ? 1.0 : -1.0, e = (1 - exp(-2.2 * v)) / 2.2
        d.n.position = V(s * (0.40 + d.v.x * e), max(0.01, height(h.kind) + d.v.y * e - 3.6 * v * v), d.v.z * e); let r = d.s * (1 - v / 0.8); d.n.scale = V(r, r, r)
    }
    cn.position = V(eye.x, eye.y, eye.z); cn.look(at: V(look.x, look.y, look.z), up: V(0, 1, 0), localFront: V(0, 0, -1)); cam.fieldOfView = CGFloat(fov)
}

let ren = SCNRenderer(device: MTLCreateSystemDefaultDevice()!, options: nil); ren.scene = scene; ren.pointOfView = cn; ren.isPlaying = false
var buf = [UInt8](repeating: 0, count: inp.w * inp.h * 4)
let ctx = CGContext(data: &buf, width: inp.w, height: inp.h, bitsPerComponent: 8, bytesPerRow: inp.w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
ctx.interpolationQuality = .high
func scr(_ v: SCNVector3) -> String { let q = ren.projectPoint(v), k = Double(inp.h) * inp.ss; return String(format: "%.1f %.1f", Double(q.x) / inp.ss, (k - Double(q.y)) / inp.ss) }
for tt in inp.times {
    let mode = Int(tt / 1000), face = mode == 1 || mode >= 4, t = tt - Double(mode) * 1000, who = mode == 4 ? 0 : mode == 5 ? 1 : inp.win   // 1 이긴 쪽 얼굴 · 2,3 다른 각도 · 4,5 홍·청 얼굴
    autoreleasepool {
        SCNTransaction.begin(); SCNTransaction.disableActions = true; pose(t); flash(t, t > inp.at ? 0.30 : t < 1.6 ? 0.16 : 0.05); neonM.diffuse.contents = [rgb(1, 0.72, 0.2), rgb(1, 0.25, 0.2), rgb(0.25, 0.6, 1)][Int(t * 5) % 3]
        if mode == 2 {   // 바닥에서 올려다봄
            let w = inp.win == 0 ? 1.0 : -1.0; cn.position = V(w * 1.75, 0.34, 1.75); cn.look(at: V(w * 0.10, 1.32, 0), up: V(0.16 * w, 1, 0), localFront: V(0, 0, -1)); cam.fieldOfView = 50
        } else if mode == 3 {   // 이긴 쪽 어깨 너머
            let w = inp.win == 0 ? 1.0 : -1.0; cn.position = V(-w * 1.75, 2.15, 1.55); cn.look(at: V(w * 0.35, 1.35, 0), up: V(-0.18 * w, 1, 0), localFront: V(0, 0, -1)); cam.fieldOfView = 44
        }
        if face {   // 필살기 직전 얼굴: 손을 내리고 노려봄
            var p = idle(t, 0); p.lh = D(0.25, 1.02, -0.30); p.rh = D(0.22, 1.00, 0.30); p.a = D(0.10, 0, -0.10); p.hd = D(-0.10, 0, 0.05)
            let f = [A, B][who]; f.set(p, at: D(-f.face * GAP, 0, 0)); let h = f.head.worldPosition, s = f.face, k = mode == 1 ? 0.35 * (t - inp.at + 1.1) : 0.0
            cn.position = V(Double(h.x) + s * (0.62 - k), Double(h.y) - 0.13, Double(h.z) + 0.36); cn.look(at: V(Double(h.x) + s * 0.02, Double(h.y) + 0.005, Double(h.z)), up: V(0.10 * s, 1, 0), localFront: V(0, 0, -1)); cam.fieldOfView = 30 }
        judge.root.isHidden = face; judge.extra.forEach { $0.isHidden = face }; let o = [A, B][1 - who], me = [A, B][who]; me.root.isHidden = false; me.extra.forEach { $0.isHidden = false }; o.root.isHidden = face; o.extra.forEach { $0.isHidden = face }
        SCNTransaction.commit(); SCNTransaction.flush()
        let im = ren.snapshot(atTime: t, with: CGSize(width: Double(inp.w) * inp.ss, height: Double(inp.h) * inp.ss), antialiasingMode: .multisampling4X)
        let ha = A.head.worldPosition, hb = B.head.worldPosition; FileHandle.standardError.write((scr(ha) + " " + scr(hb) + " " + scr(A.bones[0].worldPosition) + " " + scr(B.bones[0].worldPosition) + [A, B].map { f in [f.gl[0], f.gl[1], f.bones[11], f.bones[12]].map { " " + scr($0.worldPosition) }.joined() }.joined() + "\n").data(using: .utf8)!)
        var r = CGRect(x: 0, y: 0, width: Double(inp.w) * inp.ss, height: Double(inp.h) * inp.ss)
        ctx.draw(im.cgImage(forProposedRect: &r, context: nil, hints: nil)!, in: CGRect(x: 0, y: 0, width: inp.w, height: inp.h))
        buf.withUnsafeBytes { FileHandle.standardOutput.write(Data($0)) }
    }
}
