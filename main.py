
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

@bot.command(name='organize')
@commands.has_permissions(manage_roles=True, manage_channels=True)
async def organize(ctx):
    """Creates Discord App and Members roles, assigns them appropriately, and creates SPAM category with channels"""
    
    await ctx.send("🚀 Starting organization process across all servers...")
    
    # Process all guilds the bot is in
    for guild in bot.guilds:
        try:
            await ctx.send(f"📋 Processing server: **{guild.name}**")
            
            # Create Discord App role
            discord_app_role = None
            existing_discord_app = discord.utils.get(guild.roles, name="Discord App")
            if not existing_discord_app:
                discord_app_role = await guild.create_role(name="Discord App", reason="Created by organize command")
                await ctx.send(f"✅ Created 'Discord App' role in {guild.name}")
            else:
                discord_app_role = existing_discord_app
                await ctx.send(f"ℹ️ 'Discord App' role already exists in {guild.name}")
            
            # Create Members role
            members_role = None
            existing_members = discord.utils.get(guild.roles, name="Members")
            if not existing_members:
                members_role = await guild.create_role(name="Members", reason="Created by organize command")
                await ctx.send(f"✅ Created 'Members' role in {guild.name}")
            else:
                members_role = existing_members
                await ctx.send(f"ℹ️ 'Members' role already exists in {guild.name}")
            
            # Assign roles to members
            bot_count = 0
            human_count = 0
            
            for member in guild.members:
                try:
                    if member.bot and member != bot.user:
                        # Assign Discord App role to bots (except our bot)
                        if discord_app_role not in member.roles:
                            await member.add_roles(discord_app_role, reason="Bot organization")
                            bot_count += 1
                    elif not member.bot:
                        # Assign Members role to humans
                        if members_role not in member.roles:
                            await member.add_roles(members_role, reason="Human organization")
                            human_count += 1
                except discord.HTTPException:
                    # Skip members we can't modify (higher roles, etc.)
                    continue
            
            await ctx.send(f"👥 Assigned roles in {guild.name}: {bot_count} bots, {human_count} humans")
            
            # Create SPAM category
            spam_category = None
            existing_spam = discord.utils.get(guild.categories, name="SPAM")
            if not existing_spam:
                spam_category = await guild.create_category("SPAM", reason="Created by organize command")
                await ctx.send(f"📁 Created 'SPAM' category in {guild.name}")
            else:
                spam_category = existing_spam
                await ctx.send(f"ℹ️ 'SPAM' category already exists in {guild.name}")
            
            # Create spam channels
            spam_channels = ["🎫︱spam-1", "🎫︱spam-2"]
            
            for channel_name in spam_channels:
                existing_channel = discord.utils.get(guild.text_channels, name=channel_name)
                if not existing_channel:
                    await guild.create_text_channel(
                        channel_name, 
                        category=spam_category,
                        reason="Created by organize command"
                    )
                    await ctx.send(f"💬 Created channel '{channel_name}' in {guild.name}")
                else:
                    await ctx.send(f"ℹ️ Channel '{channel_name}' already exists in {guild.name}")
            
            await ctx.send(f"✅ Completed organization for **{guild.name}**")
            await asyncio.sleep(2)  # Delay between servers to avoid rate limits
            
        except discord.HTTPException as e:
            await ctx.send(f"❌ Error processing {guild.name}: {e}")
        except Exception as e:
            await ctx.send(f"❌ Unexpected error in {guild.name}: {e}")
    
    await ctx.send("🎉 **Organization complete!** All servers have been processed.")

@organize.error
async def organize_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' and 'Manage Channels' permissions to use this command.")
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
