import { 
  signInWithEmailAndPassword, 
  signOut, 
  onAuthStateChanged 
} from 'firebase/auth';

import { auth as firebaseAuth } from './firebase';


// Wrap Firebase auth in our own auth service interface
export const auth = {
  signIn: (email, password) => {
    return signInWithEmailAndPassword(firebaseAuth, email, password);
  },
  
  signOut: () => {
    return signOut(firebaseAuth);
  },
  
  onAuthStateChanged: (callback) => {
    return onAuthStateChanged(firebaseAuth, callback);
  },
  
  getCurrentUser: () => {
    return firebaseAuth.currentUser;
  }
};

export default auth;