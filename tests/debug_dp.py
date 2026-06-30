import sys, math
sys.path.insert(0, 'backend')
from liner_odyssey.optimization.problems.bunkering_strategy import (
    BunkeringStrategyProblem, PortBunkerInfo, VoyageSegment, TankConfig, ProblemConfig
)

config = ProblemConfig(name='debug', parameters={'tank_capacity_tons':500,'min_safety_margin_tons':50})
problem = BunkeringStrategyProblem(config=config)

cons = 85.0/24.0
segments = [
    VoyageSegment(from_port='A', to_port='B', distance_nm=2000, estimated_speed=18.0,
                  fuel_cons_per_hour_hfo=cons, fuel_cons_per_hour_vlsfo=cons),
    VoyageSegment(from_port='B', to_port='C', distance_nm=2000, estimated_speed=18.0,
                  fuel_cons_per_hour_hfo=cons, fuel_cons_per_hour_vlsfo=cons),
]
ports = [
    PortBunkerInfo(port_code='A', port_name='A', vlsfo_price=600, hfo_price=580),
    PortBunkerInfo(port_code='B', port_name='B', vlsfo_price=500, hfo_price=480),
    PortBunkerInfo(port_code='C', port_name='C', vlsfo_price=0, hfo_price=0),
]

tank_cap = 500.0
safety = 50.0
step = 50.0
num_levels = int(tank_cap / step) + 1
max_refuel = tank_cap * 0.9

INF = float('inf')
dp = [INF] * num_levels
dp[0] = 0.0
decisions = []

for i in range(3):
    new_dp = [INF] * num_levels
    new_decisions = [{} for _ in range(num_levels)]
    port = ports[i]
    price = problem._get_price(port)
    
    for level_idx in range(num_levels):
        if dp[level_idx] >= INF/2:
            continue
        current_fuel = level_idx * step
        
        if i < 2:
            seg = segments[i]
            seg_cons = problem._segment_fuel_cons(seg)
            remaining = current_fuel - seg_cons
            
            need_at_least = max(0, safety - remaining)
            min_refuel_level = 0
            if need_at_least > 0:
                min_refuel_level = int(round(need_at_least / step)) + 1
            
            if remaining >= safety:
                ri = int(round(remaining/step))
                ri = max(0, min(num_levels-1, ri))
                if new_dp[ri] > dp[level_idx]:
                    new_dp[ri] = dp[level_idx]
                    new_decisions[ri] = {'action': 'no_refuel'}
            
            start_level = max(min_refuel_level, level_idx + 1)
            if remaining < safety:
                start_level = max(start_level, int(round(max(0, safety - remaining) / step)) + 1)
            
            for tl in range(start_level, num_levels):
                tf = tl * step
                refuel_qty = tf - max(0, remaining)
                if refuel_qty <= 0:
                    continue
                if refuel_qty > max_refuel:
                    break
                extra = 0 if port.is_scheduled else port.extra_port_call_cost
                tc = dp[level_idx] + refuel_qty * price + extra
                if new_dp[tl] > tc:
                    new_dp[tl] = tc
                    new_decisions[tl] = {'action': 'refuel', 'refuel_qty': refuel_qty, 'cost': refuel_qty*price+extra}
        else:
            if current_fuel >= safety:
                if new_dp[level_idx] > dp[level_idx]:
                    new_dp[level_idx] = dp[level_idx]
                    new_decisions[level_idx] = {'action': 'arrive'}
    
    dp = new_dp
    decisions.append(new_decisions)
    
    feasible = [idx for idx, v in enumerate(dp) if v < INF/2]
    print(f'Port {i} ({port.port_code}): dp feasible states: {feasible}')
    for idx in feasible:
        d = decisions[i][idx]
        print(f'  level={idx} ({idx*step:.0f}t): cost={dp[idx]:.0f}')

min_cost = min(dp)
print(f'Min cost: {min_cost}')
if min_cost >= INF/2:
    print('INFEASIBLE')
else:
    best_idx = dp.index(min_cost)
    print(f'Best end index: {best_idx} = {best_idx*step} tons')
