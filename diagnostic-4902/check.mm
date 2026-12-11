#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#include <mln/util/unitbezier.hpp>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "extracted-helper.inc"

using mln::util::UnitBezier;

bool near(double a, double b, double tolerance = 1e-5) {
  return std::abs(a - b) < tolerance;
}
bool check(const char *label, CAMediaTimingFunction *function, const UnitBezier &expected,
           double q, double m, double r) {
  const auto got = MLNUnitBezierForMediaTimingFunction(function);
  const auto a = got.getP1(), b = got.getP2();
  const auto c = expected.getP1(), d = expected.getP2();
  const double quarter = got.solve(.25, 1e-8), mid = got.solve(.5, 1e-8),
               threeQuarter = got.solve(.75, 1e-8);
  bool pass = near(a.first,c.first) && near(a.second,c.second) &&
              near(b.first,d.first) && near(b.second,d.second) &&
              near(quarter,q,1e-4) && near(mid,m,1e-4) && near(threeQuarter,r,1e-4);
  std::printf("%s %s: (%.7f, %.7f, %.7f, %.7f) q=%.7f m=%.7f r=%.7f\n",
      label, pass ? "PASS" : "FAIL", a.first,a.second,b.first,b.second,
      quarter,mid,threeQuarter);
  return pass;
}
int main(int argc, const char **argv) {
  if (argc != 2 || (std::strcmp(argv[1],"baseline") && std::strcmp(argv[1],"candidate"))) return 2;
  const bool baseline = std::strcmp(argv[1],"baseline")==0;
  @autoreleasepool {
    const auto legacy = UnitBezier{0,0,.25,.1};
    bool nilPass = check("nil legacy", nil, legacy,
        legacy.solve(.25,1e-8), legacy.solve(.5,1e-8), legacy.solve(.75,1e-8));
    bool linear = check("linear", [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionLinear],
        {0,0,1,1}, .25,.5,.75);
    bool easeOut = check("easeOut", [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionEaseOut],
        {0,0,.58,1}, .378138,.684643,.906535);
    bool easeInOut = check("easeInEaseOut", [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionEaseInEaseOut],
        {.42,0,.58,1}, .129162,.5,.870838);
    bool custom = check("custom", [CAMediaTimingFunction functionWithControlPoints:1.0f/3.0f :0 :2.0f/3.0f :1],
        {1.0/3,0,2.0/3,1}, .15625,.5,.84375);
    const UnitBezier explicitDefault{.25,.1,.25,1};
    bool defaultPass = check("explicit default", [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionDefault],
        explicitDefault, explicitDefault.solve(.25,1e-8), explicitDefault.solve(.5,1e-8),
        explicitDefault.solve(.75,1e-8));
    // Baseline linear timing yields a linear function but different control points.
    return (nilPass && (baseline ? !linear && !easeOut && !easeInOut && !custom && !defaultPass :
                                    linear && easeOut && easeInOut && custom && defaultPass)) ? 0 : 1;
  }
}
