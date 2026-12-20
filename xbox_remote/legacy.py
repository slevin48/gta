"""Map analog controls to the old 9-class one-hot of 1_collect_data (keyboard ZQSD).

 0  1  2  3  4   5   6   7    8
[Z, S, Q, D, ZQ, ZD, SQ, SD, NOKEY]   Z throttle, S brake, Q left, D right
"""
STEER, PEDAL = 0.3, 0.2   # thresholds: stick |lx| and trigger value


def to_onehot(c, steer=STEER, pedal=PEDAL):
    go, stop = c["rt"] > pedal, c["lt"] > pedal and c["lt"] >= c["rt"]
    if go and stop:
        go = False
    left, right = c["lx"] < -steer, c["lx"] > steer
    if go and left:    k = 4
    elif go and right: k = 5
    elif stop and left:  k = 6
    elif stop and right: k = 7
    elif go:    k = 0
    elif stop:  k = 1
    elif left:  k = 2
    elif right: k = 3
    else:       k = 8
    out = [0] * 9
    out[k] = 1
    return out
