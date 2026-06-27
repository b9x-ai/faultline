"""Generate a large dbt manifest with a REAL blast radius (small core, wide cascade)."""
import json, random, sys

def gen(n_models: int, seed: int = 1):
    random.seed(seed)
    layers = 8
    core = 4                          # tiny layer-0 so a core change cascades widely
    rest = max(layers-1, n_models - core)
    per_layer = max(1, rest // (layers-1))
    nodes, layer_models = {}, []

    for L in range(layers):
        this_layer, count = [], (core if L == 0 else per_layer)
        for i in range(count):
            uid = f"model.shop.l{L}_m{i}"; name = f"l{L}_m{i}"
            if L == 0:
                cols = ["id", "amount", f"c{i}"]
                sql = f"select id, amount, c{i} from raw.src{i}"
                depends = []
            else:
                parents = random.sample(layer_models[L-1], k=min(len(layer_models[L-1]), random.randint(1,2)))
                depends = parents
                pname = parents[0].split(".")[-1]
                if random.random() < 0.6:                      # carries 'amount' onward
                    cols = ["id", "amount", f"x{L}_{i}"]
                    sql = f"select id, amount, x{L}_{i} from {pname}"
                else:
                    cols = ["id", f"x{L}_{i}"]
                    sql = f"select id, x{L}_{i} from {pname}"
            nodes[uid] = {"resource_type":"model","name":name,
                          "depends_on":{"nodes":depends},
                          "compiled_code":sql,
                          "columns":{c:{"name":c} for c in cols}}
            this_layer.append(uid)
        layer_models.append(this_layer)
    return {"nodes":nodes}, layer_models

def main(n):
    before, layers = gen(n)
    after = json.loads(json.dumps(before))
    target = layers[0][0]
    node = after["nodes"][target]
    node["columns"].pop("amount", None); node["columns"]["amount_v2"] = {"name":"amount_v2"}
    node["compiled_code"] = node["compiled_code"].replace("amount", "amount_v2")
    json.dump(before, open(f"tests/big_before_{n}.json","w"))
    json.dump(after,  open(f"tests/big_after_{n}.json","w"))
    print(f"generated {len(before['nodes'])} models (changed core: {target.split('.')[-1]})")

if __name__ == "__main__":
    main(int(sys.argv[1]))
