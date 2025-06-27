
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

@bot.command(name='done')
@commands.has_permissions(manage_roles=True, manage_channels=True)
async def done(ctx):
    """Removes admin powers from bots, creates data channel, assigns roles, and configures role display"""
    
    await ctx.send("🚀 Starting done process across all servers...")
    
    # Process all guilds the bot is in
    for guild in bot.guilds:
        try:
            await ctx.send(f"📋 Processing server: **{guild.name}**")
            
            # Remove admin powers from all bots
            admin_removed_count = 0
            for member in guild.members:
                if member.bot and member != bot.user:
                    # Remove admin permissions from bots
                    try:
                        if member.guild_permissions.administrator:
                            # Get the member's roles and remove any with admin permissions
                            roles_to_remove = [role for role in member.roles if role.permissions.administrator and role != guild.default_role]
                            if roles_to_remove:
                                await member.remove_roles(*roles_to_remove, reason="Removing admin powers from bots")
                                admin_removed_count += 1
                    except discord.HTTPException:
                        continue
            
            await ctx.send(f"🔒 Removed admin powers from {admin_removed_count} bots in {guild.name}")
            
            # Create or get Discord App role
            discord_app_role = discord.utils.get(guild.roles, name="Discord App")
            if not discord_app_role:
                discord_app_role = await guild.create_role(name="Discord App", hoist=True, reason="Created by done command")
                await ctx.send(f"✅ Created 'Discord App' role in {guild.name}")
            else:
                # Edit existing role to display separately
                await discord_app_role.edit(hoist=True, reason="Updated by done command")
                await ctx.send(f"✅ Updated 'Discord App' role display in {guild.name}")
            
            # Create or get Members role
            members_role = discord.utils.get(guild.roles, name="Members")
            if not members_role:
                members_role = await guild.create_role(name="Members", hoist=True, reason="Created by done command")
                await ctx.send(f"✅ Created 'Members' role in {guild.name}")
            else:
                # Edit existing role to display separately
                await members_role.edit(hoist=True, reason="Updated by done command")
                await ctx.send(f"✅ Updated 'Members' role display in {guild.name}")
            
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
                    continue
            
            await ctx.send(f"👥 Assigned roles in {guild.name}: {bot_count} bots, {human_count} humans")
            
            # Create data channel in SPAM category
            spam_category = discord.utils.get(guild.categories, name="SPAM")
            if spam_category:
                existing_data_channel = discord.utils.get(guild.text_channels, name="💡︱data")
                if not existing_data_channel:
                    await guild.create_text_channel(
                        "💡︱data", 
                        category=spam_category,
                        reason="Created by done command"
                    )
                    await ctx.send(f"💡 Created data channel in {guild.name}")
                else:
                    await ctx.send(f"ℹ️ Data channel already exists in {guild.name}")
            else:
                await ctx.send(f"⚠️ SPAM category not found in {guild.name}")
            
            await ctx.send(f"✅ Completed processing **{guild.name}**")
            await asyncio.sleep(2)  # Delay between servers
            
        except discord.HTTPException as e:
            await ctx.send(f"❌ Error processing {guild.name}: {e}")
        except Exception as e:
            await ctx.send(f"❌ Unexpected error in {guild.name}: {e}")
    
    await ctx.send("🎉 **Done process complete!** All servers have been processed.")

@done.error
async def done_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' and 'Manage Channels' permissions to use this command.")
    else:
        await ctx.send(f"❌ An error occurred: {error}")

@bot.command(name='list')
async def list_channels(ctx):
    """Lists all channels from SPAWN1, SPAWN2, SPAWN3, and SPAWN4 categories"""
    
    guild = ctx.guild
    spawn_categories = ['SPAWN1', 'SPAWN2', 'SPAWN3', 'SPAWN4']
    
    all_channels = []
    
    for category_name in spawn_categories:
        category = discord.utils.get(guild.categories, name=category_name)
        if category:
            # Get all text channels in this category and sort them
            channels = sorted([channel.name for channel in category.text_channels])
            all_channels.extend(channels)
        else:
            await ctx.send(f"⚠️ Category {category_name} not found")
    
    if all_channels:
        # Join all channel names with spaces
        channel_list = " ".join(all_channels)
        
        # Discord has a 2000 character limit for messages, so we might need to split
        if len(channel_list) <= 2000:
            await ctx.send(channel_list)
        else:
            # Split into chunks if the message is too long
            chunks = []
            current_chunk = ""
            
            for channel in all_channels:
                if len(current_chunk + " " + channel) <= 2000:
                    if current_chunk:
                        current_chunk += " " + channel
                    else:
                        current_chunk = channel
                else:
                    chunks.append(current_chunk)
                    current_chunk = channel
            
            if current_chunk:
                chunks.append(current_chunk)
            
            for i, chunk in enumerate(chunks):
                await ctx.send(f"**Part {i+1}/{len(chunks)}:**\n{chunk}")
    else:
        await ctx.send("❌ No channels found in SPAWN categories")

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
