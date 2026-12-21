import math
from engine import analyze
def test_analysis():
    r=analyze([{'c':100+i*.03+5*math.sin(i/5)} for i in range(400)])
    assert 0<=r['probability_up']<=1
    assert 0<=r['max_drawdown']<=1
    assert r['holdout_days']>0
