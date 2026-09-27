"""Every local r-hold (order 0) after a load: preceding load length, truth vs R2 pred for retail and shipments by steps since load."""
import sys
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

runs = le.load_runs('supply_chain')
for r in runs:
    p = le.predict('models/release/top5/R2/supply_chain', r)
    y = r['y']
    oq = np.array([a['order_quantity'] for a in r['actions']])
    recv = np.array([a['receiving_effort'] for a in r['actions']])
    t = 0
    while t < r['T']:
        if oq[t] == 0 and t > 0 and oq[t - 1] > 0:
            s = t - 1; L = 0
            while s >= 0 and oq[s] > 0:
                L += 1; s -= 1
            e = t
            while e < r['T'] and oq[e] == 0:
                e += 1
            print('%s t%d-%d  zero-hold %d steps after load of %d (mean order %.0f), recv in hold %.2f-%.2f' % (r['exp'], t + 1, e, e - t, L, oq[s + 1:t].mean(), recv[t:e].min(), recv[t:e].max()))
            for k in (0, 5, 10, 20, 30, 45, 60, 80, 100, 130, 160, 200, 300):
                if t + k < e:
                    i = t + k
                    print('   +%3d ret tr %6.0f pr %6.0f | ship tr %5.1f pr %5.1f | sup tr %5.0f pr %5.0f' % (k, y['inventory_retail'][i], p['inventory_retail'][i], y['shipments'][i], p['shipments'][i], y['inventory_supplier'][i], p['inventory_supplier'][i]))
            t = e
        else:
            t += 1
