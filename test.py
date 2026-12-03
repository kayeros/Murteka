import math

def f(x):
    return (-x)+math.exp((x - 0.2) ** 2)

# Метод перебора
def brute_force(a, b, eps):
    N = math.ceil((b - a) / eps) - 1
    X = []
    for i in range(1, N + 1):
        X.append(a + i * (b - a) / (N + 1))
    Y = []
    for x in X:
        Y.append(f(x))
    best_idx = 0
    for i in range(1, N):
        if Y[i] < Y[best_idx]:
            best_idx = i
    N_exp = N
    return X[best_idx], Y[best_idx], N_exp, N

# Пассивный оптимальный алгоритм
def passive_alg(a, b, eps):
    N_nechet = math.ceil((b - a) / eps - 1)
    N_chet = math.ceil((b - a) / eps - 2)
    if N_chet % 2 == 1:
        N_chet += 1
    N = min(N_nechet, N_chet)
    X = []
    if N % 2 == 1:
        for i in range(1, N + 1):
            X.append(a + i * (b - a) / (N + 1))
    else:
        k = N // 2
        S = (b - a) / (k + 0.5)
        for j in range(1, k + 1):
            x2j = a + j * (b - a) / (k + 1)
            X.append(x2j - S)
            X.append(x2j)

    Y = [f(x) for x in X]
    idx = Y.index(min(Y))
    N_exp = len(X)
    return X[idx], Y[idx], N_exp, N

# Метод поразрядного поиска
def search_digit(a, b, eps):
    h = (b - a) / 4
    x0 = a
    y0 = f(x0)
    N_p = math.ceil(math.log((b - a) / (2 * eps)) / math.log(4)) + 1
    N_exp = 1
    while True:
        x1 = x0 + h
        y1 = f(x1)
        N_exp += 1
        if y0 > y1:
            x0, y0 = x1, y1
            if a < x0 < b:
                continue
        if abs(h) <= eps:
            break
        x0, y0 = x1, y1
        h = -h / 4

    return x0, y0, N_exp, N_p

a, b = 0.0, 2.0
print("Метод перебора")
print(f"{'eps':>8} {'x̄':>12} {'ȳ':>12} {'N_экс':>8} {'N_p':>8}")
for eps in [1e-1, 1e-2, 1e-3, 1e-4, 1e-5]:
    x, y, N_exp, Np = brute_force(a, b, eps)
    print(f"{eps:>8.0e} {x:>12.6f} {y:>12.6f} {N_exp:>8} {Np if Np else '-':>8}")
print("\n")

print("Пассивный оптимальный алгоритм")
print(f"{'eps':>8} {'x̄':>12} {'ȳ':>12} {'N_экс':>8} {'N_p':>8}")
for eps in [1e-1, 1e-2, 1e-3, 1e-4, 1e-5]:
    x, y, N_exp, Np = passive_alg(a, b, eps)
    print(f"{eps:>8.0e} {x:>12.6f} {y:>12.6f} {N_exp:>8} {Np if Np else '-':>8}")

print("\n")
print("Метод поразрядного поиска")
print(f"{'eps':>8} {'x̄':>12} {'ȳ':>12} {'N_экс':>8} {'N_p':>8}")
for eps in [1e-1, 1e-2, 1e-3, 1e-4, 1e-5]:
    x, y, N_exp, Np = search_digit(a, b, eps)
    print(f"{eps:>8.0e} {x:>12.6f} {y:>12.6f} {N_exp:>8} {Np if Np else '-':>8}")
