from flask import Flask, render_template, request, flash, redirect, url_for
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import User, Post, Like, Follower, db
from config import Config
from datetime import datetime
import os

# Create app first
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions AFTER app
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ✅ FIXED: User methods - Now properly attached to class
def add_user_methods():
    # Lambda methods for User class
    User.has_liked = classmethod(lambda cls, self, post: Like.query.filter_by(user_id=self.id, post_id=post.id).first() is not None)
    User.followed_posts = classmethod(lambda cls, self: Post.query.join(Follower, Follower.followed_id == Post.user_id).filter(Follower.follower_id == self.id).union(Post.query.filter_by(user_id=self.id)))
    User.is_following = classmethod(lambda cls, self, user: Follower.query.filter_by(follower_id=self.id, followed_id=user.id).first() is not None)

add_user_methods()

# ✅ FAVICON + CHROME DEVTOOLS - Zero 404s
@app.route('/favicon.ico')
@app.route('/.well-known/appspecific/com.chrome.devtools.json')
def no_resource():
    return '', 204

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('feed'))
    return render_template('landing.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        if User.query.filter_by(username=request.form['username']).first():
            flash('Username already taken! Choose another.', 'error')
            return render_template('register.html')
        if User.query.filter_by(email=request.form['email']).first():
            flash('Email already registered!', 'error')
            return render_template('register.html')
        
        user = User(username=request.form['username'], email=request.form['email'])
        user.set_password(request.form['password'])
        db.session.add(user)
        db.session.commit()
        flash('Account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('feed'))
        
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(url_for('feed'))
        flash('Invalid username or password!', 'error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    username = current_user.username
    logout_user()
    flash(f'Goodbye, {username}! See you soon.', 'info')
    return redirect(url_for('index'))

@app.route('/feed')
@login_required
def feed():
    # ✅ FIXED: Use proper session context for queries
    with app.app_context():
        posts = current_user.followed_posts()(current_user).order_by(Post.timestamp.desc()).all()
    return render_template('feed.html', posts=posts)

@app.route('/post', methods=['POST'])
@login_required
def post():
    body = request.form['body'].strip()
    if 1 <= len(body) <= 500:
        mood = request.form.get('mood', '😀')
        post = Post(body=body, mood=mood, user_id=current_user.id)
        db.session.add(post)
        db.session.commit()
        flash('Post created successfully! 🎉', 'success')
    else:
        flash('Post must be 1-500 characters!', 'error')
    return redirect(url_for('feed'))

@app.route('/like/<int:post_id>')
@login_required
def like(post_id):
    post = Post.query.get_or_404(post_id)
    if not current_user.has_liked(post):
        like = Like(user_id=current_user.id, post_id=post.id)
        db.session.add(like)
        db.session.commit()
        flash('Liked!', 'success')
    return redirect(request.referrer or url_for('feed'))

@app.route('/unlike/<int:post_id>')
@login_required
def unlike(post_id):
    post = Post.query.get_or_404(post_id)
    like = Like.query.filter_by(user_id=current_user.id, post_id=post.id).first()
    if like:
        db.session.delete(like)
        db.session.commit()
        flash('Unliked!', 'info')
    return redirect(request.referrer or url_for('feed'))

@app.route('/profile/<username>')
@login_required
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    posts = user.posts.order_by(Post.timestamp.desc()).all()
    followed = current_user.is_following(user)
    
    followers_count = db.session.query(Follower).filter_by(followed_id=user.id).count()
    following_count = db.session.query(Follower).filter_by(follower_id=current_user.id).count()
    
    return render_template('profile.html', user=user, posts=posts, followed=followed, 
                          followers_count=followers_count, following_count=following_count)

@app.route('/messages')
@login_required
def messages():
    conversations = [
        {'username': 'alice_wonder', 'preview': 'Hey! Saw your post...', 'time': '2m'},
        {'username': 'john_doe', 'preview': 'Great mood post!', 'time': '1h'}
    ]
    return render_template('messages.html', conversations=conversations)

@app.route('/follow/<username>')
@login_required
def follow(username):
    user = User.query.filter_by(username=username).first()
    if user and user.id != current_user.id:
        if not current_user.is_following(user):
            current_user.follow(user)
            db.session.commit()
            flash(f'Now following {username}!', 'success')
    return redirect(url_for('profile', username=username))

@app.route('/unfollow/<username>')
@login_required
def unfollow(username):
    user = User.query.filter_by(username=username).first()
    if user:
        current_user.unfollow(user)
        db.session.commit()
        flash(f'Unfollowed {username}', 'info')
    return redirect(url_for('profile', username=username))

# Error Handlers
@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000, host='127.0.0.1')
