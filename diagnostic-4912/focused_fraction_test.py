"""Compile the exact revised interpolation helper, independent of native dependencies."""
import pathlib, subprocess, tempfile, sys
source=(pathlib.Path(sys.argv[1])/'src/mln/layout/symbol_projection.cpp').read_text()
start=source.index('static std::optional<float> perspectiveTileFraction(')
end=source.index('\n}',start)+2
helper=source[start:end]
test=r'''
#include <optional>
#include <cmath>
#include <cassert>
#include <limits>
#include <iostream>
''' + helper + r'''
static void roundtrip(float w0,float w1,float t) {
    const float s=t*w1/((1-t)*w0+t*w1);
    auto result=perspectiveTileFraction(s,w0,w1);
    assert(result && std::abs(*result-t)<1e-6);
}
int main(){
    for(float t: {0.f,.15f,.5f,.87f,1.f}){
        roundtrip(100,100,t); roundtrip(200,500,t); roundtrip(500,200,t);
    }
    assert(!perspectiveTileFraction(.5f,100,-1));
    assert(!perspectiveTileFraction(.5f,0,100));
    assert(!perspectiveTileFraction(.5f,100,std::numeric_limits<float>::infinity()));
    assert(!perspectiveTileFraction(std::numeric_limits<float>::quiet_NaN(),100,100));
    assert(!perspectiveTileFraction(1.1f,100,100));
    // Measured straight-line fixture: projected segment interpolation has equal w.
    const float scale=.0406974f, length=1500.f;
    const float screenDistance=48*.760463f;
    const auto t=perspectiveTileFraction(screenDistance/(length*scale),1474.29932f,1474.29932f);
    assert(t && *t*length>885.7602f && 48/.0625f<885.7602f);
    std::cout<<"PASS exact helper: affine, oblique, reversed, endpoints, invalid/behind-camera, measured reach "
             <<*t*length<<"\n";
}
'''
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)
    (p/'test.cpp').write_text(test)
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
