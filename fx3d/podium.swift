// 3D 시상식 (SceneKit). 표준입력 JSON {title, rows:[[이름, 글]]} → 표준출력 BGRA 장면들
import SceneKit
import Metal
import AppKit

struct In: Codable { let title: String; let rows: [[String]]; let w: Int; let h: Int; let fps: Int; let only: [Double]? }
let inp = try JSONDecoder().decode(In.self, from: FileHandle.standardInput.readDataToEndOfFile())
let END = 6.2
typealias V = SCNVector3
func rgb(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) -> NSColor { NSColor(srgbRed: r, green: g, blue: b, alpha: a) }
func prog(_ t: Double, _ s: Double, _ d: Double) -> Double { max(0, min(1, (t - s) / d)) }
func out3(_ p: Double) -> Double { 1 - pow(1 - p, 3) }
func back(_ p: Double) -> Double { let c = 1.5; return p <= 0 ? 0 : 1 + (c + 1) * pow(p - 1, 3) + c * pow(p - 1, 2) }

func canvas(_ w: Int, _ h: Int, _ f: (CGContext) -> Void) -> CGImage {
    let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    f(c); return c.makeImage()!
}
func grad(_ c: CGContext, _ cols: [NSColor], _ loc: [CGFloat], _ a: CGPoint, _ b: CGPoint) {
    c.drawLinearGradient(CGGradient(colorsSpace: nil, colors: cols.map { $0.cgColor } as CFArray, locations: loc)!, start: a, end: b, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
}
// 금속에 비칠 스튜디오 조명
let env = canvas(1024, 512) { c in
    grad(c, [rgb(0.03, 0.02, 0.05), rgb(0.12, 0.08, 0.13), rgb(0.30, 0.24, 0.30)], [0, 0.5, 1], .zero, CGPoint(x: 0, y: 512))
    for (x, y, w, h, v, warm) in [(90, 250, 70, 210, 1.0, 1.0), (300, 300, 150, 60, 1.0, 0.92), (470, 220, 34, 250, 1.0, 0.85), (600, 330, 170, 50, 1.0, 1.0), (850, 240, 80, 220, 1.0, 0.88), (0, 120, 1024, 8, 0.6, 0.7)] as [(Double, Double, Double, Double, Double, Double)] {
        c.setShadow(offset: .zero, blur: 26, color: rgb(1, 0.85, 0.6, 0.8).cgColor)
        c.setFillColor(rgb(v, v * (0.86 + 0.14 * warm), v * warm * 0.92).cgColor); c.fill(CGRect(x: x, y: y, width: w, height: h))
    }
}
func pbr(_ col: NSColor, metal: Double, rough: Double, emit: NSColor? = nil) -> SCNMaterial {
    let m = SCNMaterial(); m.lightingModel = .physicallyBased
    m.diffuse.contents = col; m.metalness.contents = metal; m.roughness.contents = rough
    if let e = emit { m.emission.contents = e }
    return m
}
let GOLD = rgb(1.0, 0.74, 0.28), SILVER = rgb(0.86, 0.89, 0.95), BRONZE = rgb(0.86, 0.50, 0.28)
let tone = [GOLD, SILVER, BRONZE]

let scene = SCNScene(), root = scene.rootNode
scene.lightingEnvironment.contents = env; scene.lightingEnvironment.intensity = 1.5
scene.background.contents = canvas(960, 640) { c in
    grad(c, [rgb(0.015, 0.01, 0.03), rgb(0.09, 0.035, 0.12), rgb(0.02, 0.012, 0.045)], [0, 0.42, 1], .zero, CGPoint(x: 0, y: 640))
}
scene.fogColor = rgb(0.03, 0.015, 0.05); scene.fogStartDistance = 16; scene.fogEndDistance = 34

let floor = SCNFloor(); floor.reflectivity = 0.42; floor.reflectionFalloffEnd = 5; floor.reflectionResolutionScaleFactor = 0.8
floor.firstMaterial = { let m = pbr(rgb(0.035, 0.025, 0.05), metal: 0.0, rough: 0.35); return m }()
root.addChildNode(SCNNode(geometry: floor))

func text(_ s: String, size: Double, depth: Double, maxW: Double, mat: [SCNMaterial], heavy: Bool = true) -> SCNNode {
    let g = SCNText(string: s, extrusionDepth: depth * 20 / size)
    g.font = NSFont(name: heavy ? "AppleSDGothicNeo-Heavy" : "AppleSDGothicNeo-Bold", size: 20) ?? NSFont.boldSystemFont(ofSize: 20)
    g.flatness = 0.08; g.chamferRadius = 0.45; g.materials = mat
    let n = SCNNode(geometry: g), (a, b) = n.boundingBox
    let k = min(size / 20, maxW / max(0.01, Double(b.x - a.x)))
    n.pivot = SCNMatrix4MakeTranslation((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2)
    n.scale = V(k, k, k)
    let h = SCNNode(); h.addChildNode(n); return h
}
func textMat(_ c: NSColor, glow: Double) -> [SCNMaterial] {
    let e = c.blended(withFraction: 1 - glow, of: .black)!
    let front = pbr(c, metal: 0.75, rough: 0.28, emit: e), side = pbr(c.blended(withFraction: 0.55, of: rgb(0.25, 0.08, 0.02))!, metal: 1, rough: 0.35)
    return [front, front, side, pbr(c, metal: 1, rough: 0.12), pbr(c, metal: 1, rough: 0.12)]
}

// 왕관: 물결치는 금 띠 + 구슬 + 보석
func crown() -> SCNNode {
    let n = SCNNode(), gold = pbr(rgb(1, 0.80, 0.36), metal: 1, rough: 0.2, emit: rgb(0.30, 0.17, 0.03)), N = 200, P = 6.0
    gold.isDoubleSided = true
    func topY(_ a: Double) -> Double { let s = abs((a * P / (2 * .pi)).truncatingRemainder(dividingBy: 1) - 0.5) * 2; return 0.30 + 0.42 * pow(s, 1.35) }
    func shell(_ r: Double, _ dir: Double) -> SCNGeometry {
        var v = [V](), nn = [V](), ix = [Int32]()
        for i in 0...N {
            let a = Double(i) / Double(N) * 2 * .pi
            for (y, f) in [(0.0, 0.0), (topY(a), 1.0)] { let R = r + 0.13 * y * f; v.append(V(cos(a) * R, y, sin(a) * R)); nn.append(V(cos(a) * dir, -0.12 * dir, sin(a) * dir)) }
            if i < N { let k = Int32(i * 2); ix += [k, k + 1, k + 2, k + 1, k + 3, k + 2] }
        }
        let g = SCNGeometry(sources: [SCNGeometrySource(vertices: v), SCNGeometrySource(normals: nn)], elements: [SCNGeometryElement(indices: ix, primitiveType: .triangles)])
        g.materials = [gold]; return g
    }
    n.addChildNode(SCNNode(geometry: shell(0.56, 1))); n.addChildNode(SCNNode(geometry: shell(0.52, -1)))
    for (y, r) in [(0.02, 0.045), (0.19, 0.022)] { let t = SCNTorus(ringRadius: 0.55 + 0.02 * y, pipeRadius: r); t.ringSegmentCount = 90; t.materials = [gold]; let q = SCNNode(geometry: t); q.position = V(0, y, 0); n.addChildNode(q) }
    let gems = [rgb(0.95, 0.04, 0.12), rgb(0.05, 0.25, 1.0), rgb(0.02, 0.75, 0.35)]
    for i in 0..<Int(P) {
        let a = Double(i) / P * 2 * .pi, R = 0.56 + 0.13 * 0.72
        let b = SCNSphere(radius: 0.068); b.materials = [pbr(rgb(1, 0.97, 0.92), metal: 0.25, rough: 0.08)]
        let q = SCNNode(geometry: b); q.position = V(cos(a) * R, 0.76, sin(a) * R); n.addChildNode(q)
        for (off, y, s) in [(0.0, 0.11, 0.062), (0.5, 0.11, 0.045), (0.0, 0.40, 0.05)] {
            let c = gems[(i + Int(off * 2) + (y > 0.2 ? 1 : 0)) % 3], g = SCNSphere(radius: s); g.isGeodesic = true; g.segmentCount = 6
            g.materials = [pbr(c, metal: 0.5, rough: 0.04, emit: c.blended(withFraction: 0.65, of: .black))]
            let aa = a + off * 2 * .pi / P, RR = 0.575 + 0.13 * (y > 0.2 ? 0.3 : 0), e = SCNNode(geometry: g); e.position = V(cos(aa) * RR, y, sin(aa) * RR); e.scale = V(1, 1.25, 1); n.addChildNode(e)
        }
    }
    return n
}
func medal(_ c: NSColor) -> SCNNode {
    let n = SCNNode(), d = SCNCylinder(radius: 0.36, height: 0.07); d.radialSegmentCount = 80; d.materials = [pbr(c.blended(withFraction: 0.45, of: .black)!, metal: 1, rough: 0.32)]
    let q = SCNNode(geometry: d); q.eulerAngles.x = .pi / 2; n.addChildNode(q)
    let t = SCNTorus(ringRadius: 0.36, pipeRadius: 0.045); t.ringSegmentCount = 80; t.materials = [pbr(c, metal: 1, rough: 0.1)]
    let r = SCNNode(geometry: t); r.eulerAngles.x = .pi / 2; n.addChildNode(r)
    let p = NSBezierPath(); for i in 0..<10 { let a = Double(i) * .pi / 5 + .pi / 2, R = i % 2 == 0 ? 0.24 : 0.10; let z = NSPoint(x: cos(a) * R, y: sin(a) * R); i == 0 ? p.move(to: z) : p.line(to: z) }; p.close()
    let s = SCNShape(path: p, extrusionDepth: 0.14); s.chamferRadius = 0.02; s.materials = [pbr(c.blended(withFraction: 0.3, of: .white)!, metal: 0.8, rough: 0.2, emit: c.blended(withFraction: 0.75, of: .black))]
    n.addChildNode(SCNNode(geometry: s)); return n
}

// 시상대 3개
struct Stand { let node: SCNNode, h: Double, start: Double, name: SCNNode, prize: SCNNode, beam: SCNNode, spot: SCNLight }
let conf: [(x: Double, h: Double, z: Double, s: Double)] = [(0, 1.95, 0, 1.75), (-2.95, 1.38, 0.25, 1.05), (2.95, 1.05, 0.25, 0.35)]
let beamImg = canvas(8, 256) { c in grad(c, [rgb(1, 1, 1, 0), rgb(1, 1, 1, 0.16), rgb(1, 1, 1, 0.55)], [0, 0.45, 1], .zero, CGPoint(x: 0, y: 256)) }
var stands = [Stand]()
for (i, r) in inp.rows.prefix(3).enumerated() {
    let c = conf[i], n = SCNNode(), W = 2.55
    let body = SCNBox(width: W, height: c.h, length: 2.0, chamferRadius: 0.09); body.chamferSegmentCount = 6
    body.materials = [pbr(rgb(0.045, 0.035, 0.06), metal: 0.55, rough: 0.22)]
    let b = SCNNode(geometry: body); b.position.y = c.h / 2; n.addChildNode(b)
    for (y, hh) in [(c.h - 0.07, 0.15), (0.10, 0.09)] {  // 금속 테두리
        let t = SCNBox(width: W + 0.10, height: hh, length: 2.10, chamferRadius: 0.04); t.materials = [pbr(tone[i], metal: 1, rough: 0.16)]
        let q = SCNNode(geometry: t); q.position.y = y; n.addChildNode(q)
    }
    let led = SCNBox(width: W + 0.03, height: 0.03, length: 2.03, chamferRadius: 0); led.materials = [pbr(.black, metal: 0, rough: 1, emit: tone[i])]
    let l = SCNNode(geometry: led); l.position.y = c.h - 0.22; n.addChildNode(l)
    let room = c.h - 0.40, big = min(1.25, room * 0.80)
    let num = text("\(i + 1)", size: big, depth: 0.16, maxW: 1.6, mat: textMat(tone[i], glow: 0.10)); num.position = V(0, 0.16 + room * 0.52, 1.05); n.addChildNode(num)
    n.position = V(c.x, -c.h - 0.1, c.z); root.addChildNode(n)
    let nm = text(r[0], size: i == 0 ? 0.74 : 0.60, depth: 0.16, maxW: i == 0 ? 3.0 : 2.6, mat: textMat(rgb(1, 0.98, 0.95), glow: 0.30))
    let pz = text(r.count > 1 ? r[1] : "", size: i == 0 ? 0.46 : 0.40, depth: 0.09, maxW: 2.6, mat: textMat(rgb(1, 0.80, 0.36), glow: 0.30))
    root.addChildNode(nm); root.addChildNode(pz)
    let cone = SCNCone(topRadius: 0.12, bottomRadius: 1.75, height: 9); cone.radialSegmentCount = 60
    let bm = SCNMaterial(); bm.lightingModel = .constant; bm.diffuse.contents = beamImg; bm.multiply.contents = tone[i]; bm.blendMode = .add; bm.writesToDepthBuffer = false; bm.isDoubleSided = true; bm.transparency = 0.2; bm.shaderModifiers = [.fragment: "float f = abs(dot(normalize(_surface.normal), normalize(_surface.view))); _output.color.rgb *= f * f * 1.5;"]
    let none = SCNMaterial(); none.transparency = 0; none.writesToDepthBuffer = false; cone.materials = [bm, none, none]
    let beam = SCNNode(geometry: cone); beam.position = V(c.x, 4.5, c.z - 0.6); beam.castsShadow = false; root.addChildNode(beam)
    let sl = SCNLight(); sl.type = .spot; sl.color = tone[i].blended(withFraction: 0.55, of: .white)!; sl.spotInnerAngle = 12; sl.spotOuterAngle = 34; sl.castsShadow = true; sl.shadowMapSize = CGSize(width: 1024, height: 1024); sl.shadowRadius = 6; sl.shadowSampleCount = 12
    let sn = SCNNode(); sn.light = sl; sn.position = V(c.x * 1.25, 9, 5); root.addChildNode(sn); sn.look(at: V(c.x, 1.2, 0))
    stands.append(Stand(node: n, h: c.h, start: c.s, name: nm, prize: pz, beam: beam, spot: sl))
}
let kr = SCNNode(), ks = crown(); kr.addChildNode(ks); kr.scale = V(1.05, 1.05, 1.05); root.addChildNode(kr)
let medals = (1..<3).map { i -> SCNNode in let m = medal(tone[i]); root.addChildNode(m); if i >= stands.count { m.isHidden = true }; return m }

let title = text(inp.title, size: 0.98, depth: 0.30, maxW: 6.6, mat: textMat(rgb(1, 0.76, 0.30), glow: 0.36)); title.position = V(0, 6.05, -1.0); root.addChildNode(title)
let brand = text("제주유흥도감", size: 0.27, depth: 0.03, maxW: 3, mat: textMat(rgb(0.95, 0.85, 0.7), glow: 0.5), heavy: false); brand.position = V(0, 6.86, -1.0); root.addChildNode(brand)

// 뒤쪽 빛 고리와 별가루
let ring = SCNTorus(ringRadius: 3.7, pipeRadius: 0.035); ring.ringSegmentCount = 160; ring.materials = [pbr(.black, metal: 0, rough: 1, emit: rgb(1, 0.66, 0.25))]
let rn = SCNNode(geometry: ring); rn.eulerAngles.x = .pi / 2; rn.position = V(0, 2.6, -3.4); root.addChildNode(rn)
let ring2 = SCNTorus(ringRadius: 4.1, pipeRadius: 0.018); ring2.ringSegmentCount = 160; ring2.materials = [pbr(.black, metal: 0, rough: 1, emit: rgb(0.75, 0.25, 0.9))]
let rn2 = SCNNode(geometry: ring2); rn2.eulerAngles.x = .pi / 2; rn2.position = V(0, 2.6, -3.6); root.addChildNode(rn2)

var seed: UInt64 = 7
func rnd(_ a: Double, _ b: Double) -> Double { seed = seed &* 6364136223846793005 &+ 1442695040888963407; return a + (b - a) * Double(seed >> 40) / Double(1 << 24) }
let paper = [rgb(1, 0.76, 0.25), rgb(1, 0.9, 0.6), rgb(0.95, 0.2, 0.35), rgb(0.35, 0.55, 1), rgb(0.8, 0.35, 0.95), rgb(0.9, 0.93, 1)].map { c -> SCNGeometry in
    let p = SCNPlane(width: 0.13, height: 0.075); let m = pbr(c, metal: 0.6, rough: 0.25, emit: c.blended(withFraction: 0.75, of: .black)); m.isDoubleSided = true; p.materials = [m]; return p }
struct Bit { let n: SCNNode, p: V, v: V, w: V, d: Double }
var bits = [Bit]()
for i in 0..<230 {
    let n = SCNNode(geometry: paper[i % paper.count]); n.castsShadow = false; root.addChildNode(n)
    let side = i % 2 == 0 ? -1.0 : 1.0
    bits.append(Bit(n: n, p: V(side * 5.4, 0.3, rnd(-1.2, 1.6)), v: V(-side * rnd(0.6, 6.6), rnd(6.5, 12.5), rnd(-1.4, 1.2)), w: V(rnd(-9, 9), rnd(-9, 9), rnd(0, 6)), d: rnd(0, 0.35)))
}
let dustG = SCNSphere(radius: 0.016); dustG.segmentCount = 8; dustG.materials = [pbr(.black, metal: 0, rough: 1, emit: rgb(1, 0.8, 0.45))]
let dust = (0..<110).map { _ -> (SCNNode, V, Double) in let n = SCNNode(geometry: dustG); n.castsShadow = false; root.addChildNode(n); return (n, V(rnd(-6, 6), rnd(0, 7), rnd(-3, 2.5)), rnd(0, 6)) }

let key = SCNLight(); key.type = .omni; key.intensity = 260; key.color = rgb(1, 0.92, 0.82); let kn = SCNNode(); kn.light = key; kn.position = V(-3, 6, 10); root.addChildNode(kn)
let rim = SCNLight(); rim.type = .omni; rim.intensity = 130; rim.color = rgb(0.7, 0.4, 1); let rmn = SCNNode(); rmn.light = rim; rmn.position = V(0, 8, -7); root.addChildNode(rmn)
let boom = SCNLight(); boom.type = .omni; boom.color = rgb(1, 0.85, 0.55); boom.intensity = 0; let bn = SCNNode(); bn.light = boom; bn.position = V(0, 4.4, 2.5); root.addChildNode(bn)

let cam = SCNCamera(); cam.fieldOfView = 34; cam.wantsHDR = true; cam.wantsExposureAdaptation = false; cam.exposureOffset = 0.15
cam.bloomIntensity = 0.38; cam.bloomThreshold = 0.95; cam.bloomBlurRadius = 12; cam.vignettingIntensity = 0.7; cam.vignettingPower = 0.9; cam.contrast = 0.08; cam.saturation = 1.1
let cn = SCNNode(); cn.camera = cam; root.addChildNode(cn)

func pose(_ t: Double) {
    for (i, s) in stands.enumerated() {
        let c = conf[i], p = prog(t, s.start, 0.75), y = -c.h - 0.1 + (c.h + 0.1) * back(p)
        s.node.position.y = CGFloat(y)
        let q = back(prog(t, s.start + 0.55, 0.45)), top = c.h + (i == 0 ? 1.78 : 1.62)
        s.name.position = V(c.x, top + 0.04 * sin(t * 2 + Double(i)), c.z + 0.4); s.name.scale = V(q, q, q)
        s.prize.position = V(c.x, top - (i == 0 ? 0.58 : 0.52) + 0.04 * sin(t * 2 + Double(i)), c.z + 0.5); s.prize.scale = V(q, q, q)
        s.name.isHidden = q <= 0.01; s.prize.isHidden = q <= 0.01
        s.beam.geometry!.firstMaterial!.transparency = CGFloat(0.34 * prog(t, s.start - 0.1, 0.4)); s.spot.intensity = CGFloat(2600 * prog(t, s.start - 0.1, 0.4))
    }
    // 왕관은 1등 머리 위(이름 위), 메달은 이름 위에서 돎
    let kp = prog(t, 2.55, 0.6), ky = conf[0].h + 2.33
    kr.position = V(0, ky + 4.2 * (1 - out3(kp)) + 0.05 * sin(t * 2.2), 0.4); kr.eulerAngles = V(0.34, 0, 0.05 * sin(t * 1.6)); ks.eulerAngles.y = CGFloat(t * 1.3); kr.isHidden = kp <= 0
    for (k, m) in medals.enumerated() where k + 1 < stands.count {
        let c = conf[k + 1], q = back(prog(t, stands[k + 1].start + 0.7, 0.45))
        m.position = V(c.x, c.h + 2.38 + 0.05 * sin(t * 2.4 + Double(k)), c.z + 0.3); m.scale = V(q, q, q); m.eulerAngles.y = CGFloat(sin(t * 1.7 + Double(k)) * 0.75); m.isHidden = q <= 0.01
    }
    let tq = back(prog(t, 0.05, 0.5)); title.scale = V(tq, tq, tq); title.eulerAngles.x = CGFloat(0.10); title.eulerAngles.y = CGFloat(0.06 * sin(t * 1.1))
    for (n, k) in [(rn, 1.0), (rn2, -1.0)] { let q = 0.9 + 0.1 * out3(prog(t, 1.75, 0.5)) + 0.012 * sin(t * 3 * k); n.scale = V(q, q, q) }
    boom.intensity = CGFloat(3200 * max(0, 1 - abs(t - 3.05) / 0.35))
    for b in bits {
        let u = t - 3.0 - b.d; b.n.isHidden = u <= 0; if u <= 0 { continue }
        let k = 1.25, e = (1 - exp(-k * u)) / k, term = 1.55  // 공기 저항이 있는 포물선
        b.n.position = V(Double(b.p.x) + Double(b.v.x) * e + 0.12 * sin(u * 4 + Double(b.w.x)), max(0.02, Double(b.p.y) + (Double(b.v.y) + term * 1.0) * e - term * u), Double(b.p.z) + Double(b.v.z) * e)
        b.n.eulerAngles = V(Double(b.w.x) * u, Double(b.w.y) * u, Double(b.w.z) * u)
    }
    for (n, p, f) in dust { n.position = V(Double(p.x) + 0.2 * sin(t * 0.7 + f), (Double(p.y) + t * 0.22).truncatingRemainder(dividingBy: 7), Double(p.z)); let s = 0.6 + 0.6 * abs(sin(t * 2 + f)); n.scale = V(s, s, s) }
    // 카메라: 아래 옆에서 돌아 나와 정면으로
    let e = { (p: Double) in p * p * (3 - 2 * p) }(prog(t, 0, 3.0)), a = -0.62 * (1 - e) + 0.07 * sin(max(0, t - 3.0) * 0.8), d = 11.6 + 2.0 * e
    cn.position = V(sin(a) * d, 1.3 + 2.1 * e, cos(a) * d); cn.look(at: V(0, 2.9 + 0.38 * e, 0))
}

let ren = SCNRenderer(device: MTLCreateSystemDefaultDevice()!, options: nil); ren.scene = scene; ren.pointOfView = cn; ren.isPlaying = false
SCNTransaction.disableActions = true
var buf = [UInt8](repeating: 0, count: inp.w * inp.h * 4)
let ctx = CGContext(data: &buf, width: inp.w, height: inp.h, bitsPerComponent: 8, bytesPerRow: inp.w * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
let times = inp.only ?? (0...Int(END * Double(inp.fps))).map { $0 == 0 ? END - 0.6 : Double($0) / Double(inp.fps) }  // 첫 장면 = 표지
for t in times {
    autoreleasepool {
        SCNTransaction.begin(); SCNTransaction.disableActions = true; pose(t); SCNTransaction.commit(); SCNTransaction.flush()
        let im = ren.snapshot(atTime: t, with: CGSize(width: inp.w, height: inp.h), antialiasingMode: .multisampling4X)
        var r = CGRect(x: 0, y: 0, width: inp.w, height: inp.h)
        ctx.draw(im.cgImage(forProposedRect: &r, context: nil, hints: nil)!, in: CGRect(x: 0, y: 0, width: inp.w, height: inp.h))
        buf.withUnsafeBytes { FileHandle.standardOutput.write(Data($0)) }
    }
}
