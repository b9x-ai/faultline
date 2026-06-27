import json

def model(name, depends, sql, cols):
    return {"resource_type":"model","name":name,
            "depends_on":{"nodes":depends},"compiled_code":sql,
            "columns":{c:{"name":c} for c in cols}}

def build(amount_col):
    return {"nodes":{
        "model.shop.stg_orders": model("stg_orders", [],
            f"select id, {amount_col} from raw.orders", ["id", amount_col]),
        # references the column explicitly -> should BREAK when renamed
        "model.shop.orders": model("orders", ["model.shop.stg_orders"],
            "select id, amount from stg_orders", ["id","amount"]),
        # uses SELECT * -> schema-change WARNING when columns change
        "model.shop.orders_audit": model("orders_audit", ["model.shop.stg_orders"],
            "select * from stg_orders", ["id","amount"]),
        # depends but doesn't touch the column -> INFO only
        "model.shop.order_count": model("order_count", ["model.shop.stg_orders"],
            "select id from stg_orders", ["id"]),
    }}

json.dump(build("amount"),       open("tests/fixtures/manifest_before.json","w"), indent=2)
json.dump(build("order_amount"), open("tests/fixtures/manifest_after.json","w"),  indent=2)
print("fixtures written")
