
import discord
from discord.ext import commands
import os
import asyncio

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.guild_messages = True

bot = commands.Bot(command_prefix='?', intents=intents)

@bot.event
async def on_ready():
    print(f'{bot.user} has logged in to Discord!')

@bot.command(name='establish')
@commands.has_permissions(manage_channels=True)
async def establish(ctx):
    """Creates 4 categories with 50 channels each"""
    guild = ctx.guild
    
    # Category configurations
    categories_config = [
        {'name': 'SPAWN1', 'prefix': '✨︱jes'},
        {'name': 'SPAWN2', 'prefix': '✨︱jam'},
        {'name': 'SPAWN3', 'prefix': '✨︱meo'},
        {'name': 'SPAWN4', 'prefix': '✨︱wob'}
    ]
    
    await ctx.send("🚀 Starting to establish categories and channels...")
    
    for category_info in categories_config:
        try:
            # Create category
            category = await guild.create_category(category_info['name'])
            await ctx.send(f"✅ Created category: {category_info['name']}")
            
            # Create 50 channels in this category
            for i in range(1, 51):
                channel_name = f"{category_info['prefix']}-{i}"
                await guild.create_text_channel(channel_name, category=category)
                
                # Add a small delay to avoid rate limits
                if i % 10 == 0:
                    await ctx.send(f"📝 Created {i}/50 channels in {category_info['name']}")
                    await asyncio.sleep(1)  # Small delay every 10 channels
            
            await ctx.send(f"✅ Completed {category_info['name']} with 50 channels!")
            
        except discord.HTTPException as e:
            await ctx.send(f"❌ Error creating {category_info['name']}: {e}")
        except Exception as e:
            await ctx.send(f"❌ Unexpected error: {e}")
    
    await ctx.send("🎉 **Establishment complete!** Created 4 categories with 200 total channels.")

@establish.error
async def establish_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Channels' permission to use this command.")
    else:
        await ctx.send(f"❌ An error occurred: {error}")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return  # Ignore unknown commands
    print(f"Error: {error}")

# Run the bot
if __name__ == "__main__":
    token = os.getenv('DISCORD_TOKEN')
    if token:
        bot.run(token)
    else:
        print("❌ DISCORD_TOKEN not found in environment variables!")
        print("Please add your Discord bot token to the Secrets tab.")
