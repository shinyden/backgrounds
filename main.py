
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

@bot.command(name='fix')
@commands.has_permissions(manage_roles=True)
async def fix(ctx):
    """Server-specific role management: removes admin from Pokétwo, assigns roles to users and bots"""
    guild = ctx.guild
    
    await ctx.send("🔧 Starting server fix process...")
    
    try:
        # Remove administration power from Pokétwo role
        poketwo_role = discord.utils.get(guild.roles, name="Pokétwo")
        if poketwo_role:
            permissions = poketwo_role.permissions
            if permissions.administrator:
                new_permissions = discord.Permissions.none()
                # Keep all permissions except administrator
                for perm, value in permissions:
                    if perm != 'administrator' and value:
                        setattr(new_permissions, perm, True)
                
                await poketwo_role.edit(permissions=new_permissions, reason="Removed admin by fix command")
                await ctx.send("✅ Removed administrator permission from Pokétwo role")
            else:
                await ctx.send("ℹ️ Pokétwo role doesn't have administrator permission")
        else:
            await ctx.send("ℹ️ Pokétwo role not found in this server")
        
        # Give manage roles permission to specific user
        target_user = guild.get_member(854233015475109888)
        if target_user:
            # Check if user already has manage roles permission
            if not target_user.guild_permissions.manage_roles:
                # Find a role that can grant manage roles or create one
                manage_role = None
                for role in guild.roles:
                    if role.permissions.manage_roles and not role.managed:
                        manage_role = role
                        break
                
                if not manage_role:
                    # Create a management role if none exists
                    manage_role = await guild.create_role(
                        name="Server Manager",
                        permissions=discord.Permissions(manage_roles=True),
                        reason="Created by fix command"
                    )
                    await ctx.send("✅ Created 'Server Manager' role")
                
                await target_user.add_roles(manage_role, reason="Fix command - grant manage roles")
                await ctx.send(f"✅ Gave manage roles permission to {target_user.display_name}")
            else:
                await ctx.send(f"ℹ️ {target_user.display_name} already has manage roles permission")
        else:
            await ctx.send("❌ User with ID 854233015475109888 not found in this server")
        
        # Get Members and Discord App roles
        members_role = discord.utils.get(guild.roles, name="Members")
        discord_app_role = discord.utils.get(guild.roles, name="Discord App")
        
        if not members_role:
            await ctx.send("❌ 'Members' role not found in this server")
            return
        
        if not discord_app_role:
            await ctx.send("❌ 'Discord App' role not found in this server")
            return
        
        # Assign roles to members
        human_count = 0
        bot_count = 0
        
        for member in guild.members:
            try:
                if member.bot:
                    # Assign Discord App role to bots
                    if discord_app_role not in member.roles:
                        await member.add_roles(discord_app_role, reason="Fix command - bot role assignment")
                        bot_count += 1
                else:
                    # Assign Members role to humans
                    if members_role not in member.roles:
                        await member.add_roles(members_role, reason="Fix command - human role assignment")
                        human_count += 1
            except discord.HTTPException:
                # Skip members we can't modify
                continue
        
        await ctx.send(f"👥 Role assignment complete: {human_count} humans got Members role, {bot_count} bots got Discord App role")
        await ctx.send("✅ **Fix process completed successfully!**")
        
    except discord.HTTPException as e:
        await ctx.send(f"❌ Discord API error: {e}")
    except Exception as e:
        await ctx.send(f"❌ Unexpected error: {e}")

@fix.error
async def fix_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ You need 'Manage Roles' permission to use this command.")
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
