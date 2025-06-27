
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

@bot.command(name='assign')
@commands.has_permissions(manage_roles=True)
async def assign(ctx):
    """Assigns Members role to humans and Discord App role to bots across all servers"""
    await ctx.send("🔄 Starting role assignment across all servers...")
    
    total_servers = 0
    successful_servers = 0
    
    for guild in bot.guilds:
        total_servers += 1
        try:
            # Get roles
            members_role = discord.utils.get(guild.roles, name="Members")
            discord_app_role = discord.utils.get(guild.roles, name="Discord App")
            
            if not members_role or not discord_app_role:
                await ctx.send(f"⚠️ Skipping {guild.name} - Missing required roles")
                continue
            
            human_count = 0
            bot_count = 0
            
            # Assign roles to all members in the guild
            for member in guild.members:
                try:
                    if member.bot:
                        # Assign Discord App role to bots
                        if discord_app_role not in member.roles:
                            await member.add_roles(discord_app_role, reason="Assign command - bot role")
                            bot_count += 1
                    else:
                        # Assign Members role to humans
                        if members_role not in member.roles:
                            await member.add_roles(members_role, reason="Assign command - human role")
                            human_count += 1
                except discord.HTTPException:
                    # Skip members we can't modify due to permissions
                    continue
            
            successful_servers += 1
            await ctx.send(f"✅ {guild.name}: {human_count} humans got Members, {bot_count} bots got Discord App")
            
        except Exception as e:
            await ctx.send(f"❌ Error in {guild.name}: {str(e)}")
    
    await ctx.send(f"🎉 **Assignment complete!** Processed {successful_servers}/{total_servers} servers successfully.")

@assign.error
async def assign_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' permission to use this command.")
    else:
        await ctx.send(f"❌ An error occurred: {error}")

@bot.command(name='roles')
@commands.has_permissions(manage_roles=True)
async def roles(ctx):
    """Creates Rare Ping and Regional Ping roles with blue color in all servers"""
    await ctx.send("🎨 Creating ping roles across all servers...")
    
    total_servers = 0
    successful_servers = 0
    blue_color = discord.Color.blue()
    
    roles_to_create = ["Rare Ping", "Regional Ping"]
    
    for guild in bot.guilds:
        total_servers += 1
        try:
            created_roles = []
            
            for role_name in roles_to_create:
                # Check if role already exists
                existing_role = discord.utils.get(guild.roles, name=role_name)
                if existing_role:
                    await ctx.send(f"ℹ️ {guild.name}: {role_name} already exists")
                    continue
                
                # Create the role
                new_role = await guild.create_role(
                    name=role_name,
                    color=blue_color,
                    reason="Created by roles command"
                )
                created_roles.append(role_name)
            
            if created_roles:
                successful_servers += 1
                await ctx.send(f"✅ {guild.name}: Created {', '.join(created_roles)}")
            
        except discord.HTTPException as e:
            await ctx.send(f"❌ Error in {guild.name}: {e}")
        except Exception as e:
            await ctx.send(f"❌ Unexpected error in {guild.name}: {e}")
    
    await ctx.send(f"🎉 **Role creation complete!** Processed {successful_servers}/{total_servers} servers successfully.")

@roles.error
async def roles_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' permission to use this command.")
    else:
        await ctx.send(f"❌ An error occurred: {error}")

@bot.command(name='add')
@commands.has_permissions(manage_roles=True, manage_guild=True)
async def add(ctx):
    """Assigns Discord App role to specific bots and Members role to specific users across all servers, plus sets notifications to mentions only"""
    await ctx.send("🔄 Starting role assignment for specific users and setting notifications...")
    
    # Specific bot IDs that should get Discord App role
    bot_ids = [854233015475109888, 874910942490677270, 716390085896962058, 550613223733329920]
    
    # Specific user IDs that should get Members role
    user_ids = [1378316838110363674, 1378623632388919336, 1197532400964599881, 1378605445563813961, 1378659231229673535, 1379029109375504455]
    
    total_servers = 0
    successful_servers = 0
    
    for guild in bot.guilds:
        total_servers += 1
        try:
            # Get roles
            members_role = discord.utils.get(guild.roles, name="Members")
            discord_app_role = discord.utils.get(guild.roles, name="Discord App")
            
            if not members_role or not discord_app_role:
                await ctx.send(f"⚠️ Skipping {guild.name} - Missing required roles")
                continue
            
            bot_assigned = 0
            user_assigned = 0
            
            # Assign Discord App role to specific bots
            for bot_id in bot_ids:
                try:
                    member = guild.get_member(bot_id)
                    if member and member.bot:
                        if discord_app_role not in member.roles:
                            await member.add_roles(discord_app_role, reason="Add command - specific bot assignment")
                            bot_assigned += 1
                except Exception:
                    continue
            
            # Assign Members role to specific users
            for user_id in user_ids:
                try:
                    member = guild.get_member(user_id)
                    if member and not member.bot:
                        if members_role not in member.roles:
                            await member.add_roles(members_role, reason="Add command - specific user assignment")
                            user_assigned += 1
                except Exception:
                    continue
            
            # Set default notification settings to mentions only
            try:
                await guild.edit(default_notifications=discord.NotificationLevel.only_mentions)
                notification_status = "✅ Notifications set to mentions only"
            except Exception as e:
                notification_status = f"❌ Failed to set notifications: {e}"
            
            successful_servers += 1
            await ctx.send(f"✅ {guild.name}: {bot_assigned} bots got Discord App, {user_assigned} users got Members. {notification_status}")
            
        except Exception as e:
            await ctx.send(f"❌ Error in {guild.name}: {str(e)}")
    
    await ctx.send(f"🎉 **Assignment complete!** Processed {successful_servers}/{total_servers} servers successfully.")

@add.error
async def add_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' and 'Manage Server' permissions to use this command.")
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
