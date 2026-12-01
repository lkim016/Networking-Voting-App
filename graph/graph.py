"""
Graph - Concurrent Clients
Run this script to produce graph for Concurrent Clients
- bar chart with three bars — 1 client (0.919 ms), 3 clients (0.682 ms), 5 clients (2.911 ms). Shows the scaling trend
  clearly.

Usage: run script to produce the graphs
"""

import matplotlib.pyplot as plt
import numpy as np

x = [1, 3, 5]
y = [0.919, 0.682, 2.911]

plt.plot(x, y)
plt.xlabel("Clients")
plt.ylabel("Avg Response Time")
plt.title("Concurrent Clients Line Plot")
plt.savefig("graph.png")
