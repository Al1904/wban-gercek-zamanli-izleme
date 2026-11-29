"""
Spark Structured Streaming isi

Kafka'daki "wban-raw" konusunu canli okur ve iki is yapar:
  1) Her olcumu alarm kontrolunden gecirip InfluxDB'ye "wban_raw" olarak yazar.
  2) Her sensor tipi icin 10 saniyelik pencerelerde ortalama/min/maks/alarm sayisi
     hesaplayip InfluxDB'ye "wban_agg" olarak yazar.
"""
import os
import urllib.request

from pyspark.sql import SparkSession, functions as F, types as T

INFLUX_URL = os.environ.get("INFLUX_URL", "http://influxdb:8086")
INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN", "wban-super-secret-token")
INFLUX_ORG = os.environ.get("INFLUX_ORG", "wban")
INFLUX_BUCKET = os.environ.get("INFLUX_BUCKET", "wban")
KAFKA = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")

spark = SparkSession.builder.appName("wban-stream").getOrCreate()
spark.sparkContext.setLogLevel("WARN")

# Node-RED'in Kafka'ya yazdigi JSON mesajin yapisi
sema = T.StructType([
    T.StructField("node", T.IntegerType()),
    T.StructField("sensor", T.StringType()),
    T.StructField("value", T.DoubleType()),
    T.StructField("unit", T.StringType()),
    T.StructField("ts", T.LongType()),
])

ham = (spark.readStream.format("kafka")
       .option("kafka.bootstrap.servers", KAFKA)
       .option("subscribe", "wban-raw")
       .option("startingOffsets", "latest")
       .option("failOnDataLoss", "false")
       .load())

veri = (ham.select(F.from_json(F.col("value").cast("string"), sema).alias("d"))
        .select("d.*")
        .where(F.col("sensor").isNotNull())
        .withColumn("event_time", (F.col("ts") / 1000).cast("timestamp")))

# Alarm kurallari (esik degerleri)
alarm = (
    ((F.col("sensor") == "ekg") & (F.col("value") > 120)) |
    ((F.col("sensor") == "nabiz") & ((F.col("value") > 100) | (F.col("value") < 50))) |
    ((F.col("sensor") == "sicaklik") & (F.col("value") >= 38.0)) |
    ((F.col("sensor") == "tansiyon") & (F.col("value") > 140))
)
veri = veri.withColumn("alarm", F.when(alarm, 1).otherwise(0))


def influx_yaz(satirlar):
    if not satirlar:
        return
    url = (f"{INFLUX_URL}/api/v2/write?org={INFLUX_ORG}"
           f"&bucket={INFLUX_BUCKET}&precision=ms")
    istek = urllib.request.Request(
        url, data="\n".join(satirlar).encode(), method="POST",
        headers={"Authorization": f"Token {INFLUX_TOKEN}",
                 "Content-Type": "text/plain; charset=utf-8"})
    urllib.request.urlopen(istek, timeout=10).read()


def ham_yaz(df, batch_id):
    satirlar = [
        f"wban_raw,sensor={r.sensor},node={r.node} value={r.value},alarm={r.alarm}i {r.ts}"
        for r in df.collect()
    ]
    influx_yaz(satirlar)
    alarmlar = sum(1 for s in satirlar if "alarm=1i" in s)
    print(f"[batch {batch_id}] {len(satirlar)} olcum yazildi, {alarmlar} alarm")


def ozet_yaz(df, batch_id):
    satirlar = []
    for r in df.collect():
        bitis_ms = int(r.window.end.timestamp() * 1000)
        satirlar.append(
            f"wban_agg,sensor={r.sensor} avg={r.avg:.2f},min={r.min},max={r.max},"
            f"count={r.n}i,alarms={r.alarms}i {bitis_ms}")
    influx_yaz(satirlar)


q1 = (veri.writeStream.foreachBatch(ham_yaz)
      .option("checkpointLocation", "/tmp/chk/raw")
      .trigger(processingTime="2 seconds")
      .start())

ozet = (veri.withWatermark("event_time", "30 seconds")
        .groupBy(F.window("event_time", "10 seconds"), "sensor")
        .agg(F.avg("value").alias("avg"), F.min("value").alias("min"),
             F.max("value").alias("max"), F.count("*").alias("n"),
             F.sum("alarm").alias("alarms")))

q2 = (ozet.writeStream.outputMode("update").foreachBatch(ozet_yaz)
      .option("checkpointLocation", "/tmp/chk/agg")
      .trigger(processingTime="5 seconds")
      .start())

print("Spark akisi basladi: Kafka(wban-raw) -> InfluxDB(wban)")
spark.streams.awaitAnyTermination()
