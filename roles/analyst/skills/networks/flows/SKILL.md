---
name: networks-flows
description: How much can move, and at what cost. Max flow and min cut, transportation and transshipment as min-cost flow, dummy nodes for unbalanced supply, and the checks on a flow.
---

Use this when Drake asks: what is the most we can move or deliver? Which link limits it? Who ships what to whom at the lowest cost?

- Max flow: add one source joined to every supply point with the supply as capacity, and one sink if there are several destinations. `nx.maximum_flow(G, s, t)` returns the value and the flow on each link.
- The min cut equals the max flow. `nx.minimum_cut(G, s, t)` returns the value and the two node sets; the links from the source side to the sink side are the bottleneck. Widening a link outside the cut gains nothing, and widening a cut link gains until another cut binds.
- Min-cost flow: node attribute `demand` (negative for supply, positive for need), link attributes `weight` (unit cost) and `capacity`. `nx.network_simplex(G)` returns cost and flow. Costs and capacities should be whole numbers for networkx; scale cents or hours first.
- Total supply must equal total demand. If supply is larger, add a dummy demand node for the gap at zero cost from each source; if demand is larger, add a dummy supplier at a high cost per unit and read its flow as the shortfall.
- Transshipment adds middle nodes (hubs, inspection sites) with zero net demand. A processing limit on a hub becomes a capacity: split the node into in and out, joined by a link with that capacity.
- Whole inputs give whole flows from the simplex solution. A yes-or-no choice on a link (a fixed cost to open a route) needs an integer program.
- Profit maximization is min-cost flow with negative costs on selling links; check no negative cycle exists.
- Check every answer in code: for each node, flow out − flow in equals its supply, no link exceeds capacity, and cost equals the sum of unit cost × flow.
- Flow is a plan for one period at steady rates. Time-varying capacity needs the same graph copied once per period.
- Link capacity is a claim to verify with Drake. Quoted limits are often soft.

Worked case (ISYE 3103, Max Flow Examples.pdf, Example 1; inputs as printed):
- Daytona plant 250 per day, Panama City plant 200, roads Daytona to Panama City 150, Daytona to Atlanta 75, Panama City to Atlanta 200, Atlanta to Charlotte 250, Panama City to Charlotte 100. Max flow is 350 per day. The min cut is the two roads into Charlotte, 250 + 100. Widening Daytona to Atlanta to 500 leaves 350; widening Atlanta to Charlotte to 300 gives 375. The answer is computed; the file prints the problem only.
Worked case (ISYE 3103, Assignment and Transportation Examples-June9.pdf, Transportation Example 2; inputs as printed):
- two centers with 200 each, stores wanting 50, 75, 200, costs A to Atlanta 15, Chicago 10, New York 8, B to Atlanta 4, Chicago 16, New York 11, at most 175 per link. A dummy node takes the 75 spare units. Min cost is $2,775: A ships 75 to Chicago and 125 to New York, B ships 50 to Atlanta and 75 to New York, 75 left at B. Computed.

The same shape answers: how many posts per day a team pipeline can clear and which stage limits it, how to spread client ad budget across channels with caps, how to allocate consultant hours to projects at the lowest cost.

Report: the flow value or cost, the bottleneck links, any dummy flow and what it means, and the flow-conservation check.
