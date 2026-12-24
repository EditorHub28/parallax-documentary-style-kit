#!/usr/bin/env python3
"""mapcard.py <out.png> <lat0> <lon0> <lat1> <lon1> [zoom=12] : real street map (OpenStreetMap tiles) for a map card.
Prints where the two points are, in 0..1 of the picture. The credit "(c) OpenStreetMap contributors" has to stay on the card: render.py writes it.
Use the town or a landmark, never a client's private address, unless the listing itself is public."""
import sys, math, time, urllib.request, numpy as np, cv2
def xy(lat, lon, z): n = 2**z; return (lon+180)/360*n, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
def main():
    out = sys.argv[1]; a0, o0, a1, o1 = map(float, sys.argv[2:6]); z = int(sys.argv[6]) if len(sys.argv) > 6 else 12; p, q = xy(a0, o0, z), xy(a1, o1, z); cx, cy = (p[0]+q[0])/2, (p[1]+q[1])/2; hw = max(1.6, abs(p[0]-q[0])/2+1.1); hh = max(2., abs(p[1]-q[1])/2+1.3); X0, X1, Y0, Y1 = int(cx-hw), int(cx+hw)+1, int(cy-hh), int(cy+hh)+1; rows = []
    for y in range(Y0, Y1):
        r = []
        for x in range(X0, X1):
            u = f'https://tile.openstreetmap.org/{z}/{x}/{y}.png'; d = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'realtor-kit/1.0 (map card for a video)'}), timeout=20).read(); r.append(cv2.imdecode(np.frombuffer(d, np.uint8), 1)); time.sleep(.05)
        rows.append(np.hstack(r))
    im = np.vstack(rows).astype(np.float32)/255; g = im.mean(2, keepdims=True); im = g + (im-g)*.8; im = np.clip((im-.5)*1.12 + .52, 0, 1); im = cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC); cv2.imwrite(out, (np.clip(im, 0, 1)*255).astype(np.uint8))
    for n, k in (('A', p), ('B', q)): print(n, round((k[0]-X0)/(X1-X0), 4), round((k[1]-Y0)/(Y1-Y0), 4))
    print('size', im.shape[1], 'x', im.shape[0])
if __name__ == '__main__': main()
