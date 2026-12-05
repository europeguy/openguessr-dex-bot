import random
import sqlite3
import discord
from discord.ext import commands
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
conn = sqlite3.connect("dex.db")
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_dex (
        user_id INTEGER,
        card_id TEXT,
        country TEXT,
        count INTEGER,
        PRIMARY KEY (user_id, card_id)
    )
""")
cursor.execute("""
    CREATE TABLE IF NOT EXISTS server_settings (
        guild_id INTEGER PRIMARY KEY,
        spawn_channel_id INTEGER
    )
""")
conn.commit()
LOCATIONS = [
    {
        "id": "malaysia_1",
        "country": "Malaysia",
        "image": "https://cdn.imgchest.com/files/ad9955261f24.jpeg",
        "weight": 50,
    },
    {
        "id": "namibia_1",
        "country": "Namibia",
        "image": "https://cdn.imgchest.com/files/b746d83c59fd.jpeg",
        "weight": 20,
    },
    {
        "id": "united_states_1",
        "country": "United States",
        "image": "https://cdn.imgchest.com/files/8b1e10a0bbc0.jpeg",
        "weight": 100,
    },
    {
        "id": "united_states_2",
        "country": "United States",
        "image": "https://cdn.imgchest.com/files/eb94399be121.jpeg",
        "weight": 100,
    },
    {
        "id": "nigeria_1",
        "country": "Nigeria",
        "image": "https://cdn.imgchest.com/files/a804c97eeeb4.jpeg",
        "weight": 20,
    },
    {
        "id": "canada_1",
        "country": "Canada",
        "image": "https://cdn.imgchest.com/files/b63f3a717d43.jpeg",
        "weight": 100,
    },
    {
        "id": "japan_1",
        "country": "Japan",
        "image": "https://cdn.imgchest.com/files/5c98d864161b.jpeg",
        "weight": 100,
    },
    {
        "id": "paraguay_1",
        "country": "Paraguay",
        "image": "https://cdn.imgchest.com/files/18aff1e6acfe.jpeg",
        "weight": 10,
    },
    {
        "id": "united_kingdom_1",
        "country": "United Kingdom",
        "image": "https://cdn.imgchest.com/files/9f91499b8e21.jpeg",
        "weight": 75,
    },
    {
        "id": "brazil_1",
        "country": "Brazil",
        "image": "https://cdn.imgchest.com/files/6bb9486d6ab9.jpeg",
        "weight": 100,
    },
    {
        "id": "Germany_1",
        "country": "Germany",
        "image": "https://cdn.imgchest.com/files/affcd3522ac1.jpeg",
        "weight": 75,
    },
    {
        "id": "greece_1",
        "country": "Greece",
        "image": "https://cdn.imgchest.com/files/fe9f3efb0d9c.jpeg",
        "weight": 75,
    },
]
active_spawn = None
message_counter = 0
SPAWN_THRESHOLD = 10

@bot.event
async def on_ready():
  print(f"Logged in as {bot.user}")

@bot.event
async def on_message(message):
  global active_spawn, message_counter
  if message.author.bot:
    return
  if message.guild is None:
    await bot.process_commands(message)
    return
  cursor.execute(
      "SELECT spawn_channel_id FROM server_settings WHERE guild_id = ?",
      (message.guild.id,),
  )
  row = cursor.fetchone()
  spawn_channel_id = row[0] if row else None
  if active_spawn is not None:
    if message.channel.id == active_spawn["message"].channel.id:
      guess = message.content.strip().lower()
      correct_country = active_spawn["location"]["country"].lower()
      if guess == correct_country:
        current_active = active_spawn
        active_spawn = None
        try:
          await current_active["message"].edit(
              content=f"Caught by {message.author.mention}."
          )
        except Exception:
          pass
        user_id = message.author.id
        card_id = current_active["location"]["id"]
        country = current_active["location"]["country"]
        cursor.execute(
            "SELECT count FROM user_dex WHERE user_id = ? AND card_id = ?",
            (user_id, card_id),
        )
        row_dex = cursor.fetchone()
        if row_dex:
          new_count = row_dex[0] + 1
          cursor.execute(
              "UPDATE user_dex SET count = ? WHERE user_id = ? AND card_id = ?",
              (new_count, user_id, card_id),
          )
        else:
          new_count = 1
          cursor.execute(
              "INSERT INTO user_dex (user_id, card_id, country, count) VALUES (?, ?, ?, ?)",
              (user_id, card_id, country, new_count),
          )
        conn.commit()
        cursor.execute(
            "SELECT COUNT(DISTINCT country) FROM user_dex WHERE user_id = ?",
            (user_id,),
        )
        unique_countries = cursor.fetchone()[0]
        await message.channel.send(
            f"{message.author.mention} caught {country}! Count: {new_count}."
            f" Unique country score: {unique_countries}."
        )
  if spawn_channel_id and message.channel.id == spawn_channel_id:
    message_counter += 1
    if message_counter >= SPAWN_THRESHOLD:
      message_counter = 0
      if active_spawn and active_spawn["message"]:
        try:
          await active_spawn["message"].edit(
              content="Expired (No one guessed in time).", embed=None
          )
        except Exception:
          pass
      location = random.choices(
          LOCATIONS, weights=[loc["weight"] for loc in LOCATIONS]
      )[0]
      channel = message.channel
      embed = discord.Embed(title="Location appeared", color=0x2B2D31)
      embed.set_image(url=location["image"])
      sent_message = await channel.send(
          "Type the country name to catch.", embed=embed
      )
      active_spawn = {"location": location, "message": sent_message}
  await bot.process_commands(message)

@bot.command(name="put")
@commands.has_permissions(administrator=True)
async def put(ctx):
  cursor.execute(
      """
        INSERT INTO server_settings (guild_id, spawn_channel_id) 
        VALUES (?, ?) 
        ON CONFLICT(guild_id) DO UPDATE SET spawn_channel_id = ?
    """,
      (ctx.guild.id, ctx.channel.id, ctx.channel.id),
  )
  conn.commit()
  await ctx.send(f"Spawn channel set to {ctx.channel.mention}!")

@bot.command(name="dex")
async def dex(ctx):
  cursor.execute(
      "SELECT country, SUM(count) FROM user_dex WHERE user_id = ? GROUP BY"
      " country",
      (ctx.author.id,),
  )
  rows = cursor.fetchall()
  if not rows:
    await ctx.send("Dex is empty.")
    return
  desc = "\n".join([f"{country}: {count}" for country, count in rows])
  cursor.execute(
      "SELECT COUNT(DISTINCT country) FROM user_dex WHERE user_id = ?",
      (ctx.author.id,),
  )
  unique = cursor.fetchone()[0]
  embed = discord.Embed(
      title=f"{ctx.author.name} Dex",
      description=f"Unique Country Points: {unique}\n\n{desc}",
  )
  await ctx.send(embed=embed)
import os
bot.run(os.environ.get("DISCORD_TOKEN"))
